const hint = document.querySelector("#hint");
const button = document.querySelector("button");
function describe(state) {
  if (state?.status === "synced") {
    return new Date(state.at).toLocaleTimeString("zh-TW", {hour12: false}) + " 已同步";
  }
  return state?.status === "failed" ? "未連接 Astra" : "尚未同步";
}
async function refresh() {
  const products = ["chatgpt", "codex", "gemini"];
  const states = await chrome.storage.session.get(products);
  for (const key of products) {
    document.getElementById(key).textContent = describe(states[key]);
  }
}
refresh();
chrome.storage.onChanged.addListener(refresh);
async function offerRefresh() {
  const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
  const key = "refresh-" + tab.id;
  const checkbox = document.querySelector("input");
  checkbox.checked = (await chrome.storage.session.get(key))[key] === true;
  if (!checkbox.checked && !await chrome.tabs.sendMessage(tab.id, {action: "canRefresh"})) return;
  document.querySelector("label").hidden = false;
  checkbox.onchange = () => chrome.storage.session.set({[key]: checkbox.checked});
}
offerRefresh().catch(() => {});
button.addEventListener("click", async () => {
  button.disabled = true;
  try {
    const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
    const state = await chrome.tabs.sendMessage(tab.id, {action: "read"});
    if (state?.status === "synced") hint.textContent = "已送到這台電腦的 Astra。";
    else if (state?.status === "failed") hint.textContent = "請先在 Astra 的額度設定中連接 Chrome。";
    else hint.textContent = "尚未找到百分比。請展開用量限制或額度面板後再試。";
  } catch {
    hint.textContent = "請在 Chrome 中開啟或重新整理 Gemini 或 ChatGPT 的用量頁面。";
  } finally {
    button.disabled = false;
  }
});
