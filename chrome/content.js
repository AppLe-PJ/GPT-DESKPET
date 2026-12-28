// Isolated extension world, top frame only. No form values, tokens or page requests.
(() => {
  const gemini = location.hostname === "gemini.google.com";
  const sensitive = [
    "nav", "aside", "textarea", "form", "[contenteditable]",
    "[data-message-author-role]", "[data-testid^=conversation-turn]", ".markdown",
    "user-query", "model-response", "message-content", "conversation-container",
    ".conversation-container", ".chat-history", "pre", "code",
  ].join(",");
  const excluded = sensitive + ",[aria-hidden=true]";
  const usagePage = () => /(?:^|[\/#-])usage(?:[-\/?#]|$)/i.test(location.pathname + location.hash);
  const canRefresh = () => gemini && usagePage() &&
    !document.querySelector("form,textarea,[contenteditable=true],input:not([type=hidden])");
  const candidates = [
    "[role=menu]", "[role=dialog]", "[role=tooltip]", "[data-radix-popper-content-wrapper]",
    "[class*=usage i]", "[class*=quota i]", "[data-testid*=usage i]",
    "[data-testid*=rate-limit i]", "[class*=rate-limit i]", "[class*=limit-card i]",
    "h1", "h2", "[role=heading]", "[role=progressbar]", "progress",
    "usage-limits", "usage-page", "usage-limits-page", "usage-settings"
  ].join(",");
  const title = /^(?:用量限制|使用量限制|用量上限|使用額度來源|用量|usage(?: limits?)?)/i;
  const allowedPanel = /目前用量|每[週周]上限|5\s*小[時时]|current usage|weekly limit|5[- ]hour/i;

  function extract() {
    const product = gemini ? "gemini" : /^\/codex(?:\/|$)/.test(location.pathname) ? "codex" : "chatgpt";
    const scopes = new Set();
    if (usagePage()) {
      for (const main of document.querySelectorAll("main, [role=main], usage-limits, usage-page")) {
        scopes.add(main);
      }
    }
    for (const el of document.querySelectorAll(candidates)) {
      if (el.closest(excluded)) continue;
      const heading = el.matches("h1,h2,[role=heading]");
      if (heading && !title.test(el.innerText.trim())) continue;
      scopes.add(el);
      // The percentage and reset are often siblings of the heading or bar.
      let ancestor = el.parentElement;
      for (let i = 0; ancestor && i < 4; ++i, ancestor = ancestor.parentElement) {
        if (ancestor.matches("html,body,nav,aside,main,[role=main]")) break;
        scopes.add(ancestor);
      }
    }
    let best = null;
    let score = 0;
    for (const el of scopes) {
      if (el.closest(excluded) || el.querySelector(sensitive)) continue;
      if (!el.getClientRects().length || getComputedStyle(el).visibility !== "visible") continue;
      const text = el.innerText;
      if (!text || text.length > 1800 || !text.includes("%") && !text.includes("％")) continue;
      if (!allowedPanel.test(text)) continue;
      const result = AstraUsage.parsePanel(text, product);
      if (!result) continue;
      const quality = result.rows.length * 10 + result.rows.filter(row => row.reset).length * 2
        + Number(!!result.plan) + Number(!!result.points);
      if (quality > score) {
        best = result;
        score = quality;
      }
    }
    return best;
  }

  let timer, last, sentAt = 0, busy = false;
  async function sync(force = false) {
    if (busy || !chrome.runtime.id) return;
    const packet = extract();
    if (!packet) return {status: "missing"};
    const key = JSON.stringify(packet);
    if (!force && key === last) return {status: "synced", at: sentAt};
    busy = true;
    try {
      const result = await chrome.runtime.sendMessage(packet);
      if (result?.status === "synced") {
        last = key;
        sentAt = result.at;
      }
      return result;
    } finally {
      busy = false;
    }
  }

  function schedule() {
    if (timer || (document.hidden && !usagePage()) || !chrome.runtime.id) return;
    timer = setTimeout(() => {
      timer = null;
      sync().catch(() => {});
    }, 450);
  }
  chrome.runtime.onMessage.addListener((msg, sender, respond) => {
    if (msg?.action === "canRefresh") {
      respond(canRefresh() && !!extract());
      return;
    }
    if (msg?.action !== "read") return;
    sync(true).then(respond).catch(() => respond({status: "failed"}));
    return true;
  });
  document.addEventListener("visibilitychange", schedule);
  // Reload only an explicitly opted-in, inactive, dedicated usage page in this tab.
  if (gemini) setInterval(async () => {
    if (!chrome.runtime.id || !document.hidden || !canRefresh() || !extract()) return;
    const enabled = await chrome.runtime.sendMessage({action: "refreshEnabled"}).catch(() => false);
    if (enabled && document.hidden && canRefresh()) location.reload();
  }, 300000);
  window.addEventListener("pageshow", schedule);
  new MutationObserver(schedule).observe(document.body, {childList: true, subtree: true, characterData: true});
  schedule();
})();
