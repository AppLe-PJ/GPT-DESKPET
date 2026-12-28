const host = "org.gptdeskpet.astra";

chrome.runtime.onMessage.addListener((packet, sender, reply) => {
  if (sender.id !== chrome.runtime.id || sender.frameId !== 0 || !sender.tab) return;
  const url = new URL(sender.url);
  if (url.origin === "https://gemini.google.com" && packet.action === "refreshEnabled") {
    const key = "refresh-" + sender.tab.id;
    chrome.storage.session.get(key).then(data => reply(data[key] === true));
    return true;
  }
  const product = url.origin === "https://gemini.google.com" ? "gemini" :
    url.origin === "https://chatgpt.com" ? (/^\/codex(?:\/|$)/.test(url.pathname) ? "codex" : "chatgpt") : null;
  if (!product || packet.product !== product) return;
  chrome.runtime.sendNativeMessage(host, packet, result => {
    const failed = chrome.runtime.lastError || !result?.ok;
    const state = {status: failed ? "failed" : "synced", at: Date.now()};
    chrome.storage.session.set({[product === "gemini" ? "gemini" : "openai"]: state});
    reply(state);
  });
  return true;
});

chrome.tabs.onRemoved.addListener(tabId => chrome.storage.session.remove("refresh-" + tabId));
