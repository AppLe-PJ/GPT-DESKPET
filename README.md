# Astra · 白龍娘桌寵

<img src="assets/astra/idle.png" alt="待機的 Astra" width="148"> <img src="assets/astra/surprised.png" alt="驚訝" width="148"> <img src="assets/astra/dizzy.png" alt="暈眩" width="148">

Astra 會待在桌面最上層。可以拖著她到處走、跟她說話，也可以讓她縮到右側，只留下兩個方案額度圓環。

## Windows 10／11 x64

[下載最新 Windows 版](https://github.com/AppLe-PJ/GPT-DESKPET/releases/latest/download/Astra-Windows-x64.zip) · [歷史版本](https://github.com/AppLe-PJ/GPT-DESKPET/tags)

1. 完整解壓縮 `Astra-Windows-x64.zip`。請將 `Astra.exe`、`Chrome` 與 `_internal` 保留在同一資料夾。
2. 執行 `Astra.exe`，首次啟動會出現在桌面右下方。不需另外安裝 Python。此版本未使用程式碼簽章。
3. 雙擊桌寵，按 Codex 或 Gemini 卡片選擇額度來源。沒有設定時顯示虛線圈。

| 操作 | 效果 |
| --- | --- |
| 單擊 | 換一種心情，說一句話 |
| 按住或拖曳 | 提起 Astra，隨手勢擺動。放開後記住桌面位置 |
| 快速來回晃動 | 暫時變成蚊香眼 |
| 雙擊 | 開啟或關閉隨手記。可拖動標題移動記事本 |
| 右鍵 | 切換記事本、收起、調整大小或結束 |
| 點桌寵上方的箭頭，或隨手記的「收起」 | 縮到當前螢幕的右側 |
| 移到右側圓環上 | 查看剩餘比例、資料來源和重設資訊 |
| 點右側任一圖示 | 在原來的位置展開 Astra |

筆記自動保存在本機，也可按 Ctrl+S。Windows 預設資料夾為 `%LOCALAPPDATA%\GPT-DESKPET\Astra`。其中 `note.txt` 是 UTF-8 純文字，沒有加密或上傳。更換版本前請先結束舊版。

## 桌面畫面

雙擊 Astra 可在旁邊開啟隨手記。下圖使用測試資料示範。

![Astra 和隨手記](docs/Astra-notes.png)

收起後兩個圖示和圓環會併入右側的灰階膠囊。滑鼠移到圖示上，圓角提示框才會顯示數字。

![收起狀態](docs/Astra-compact.png)

![Codex 提示框](docs/Astra-codex.png) ![Gemini 提示框](docs/Astra-dock.png)

## 方案剩餘額度

雙擊 Astra 再點額度卡即可選擇資料來源。圓環呈現各項有效上限中最低的剩餘百分比。滑鼠移上會列出各項數值、重設時間及最後更新時間。多個來源不會混算。虛線圈表示尚未取得可用的額度，實心底圈沒有深色弧線則表示剩餘 0%。

### 連接 Codex 桌面版

1. 在本機 Codex 登入你的 ChatGPT 帳號。按左邊的卡片，選「Codex · 本機同步」，按「同步額度」。
2. Astra 先尋找已安裝的 Codex CLI，找不到時會嘗試 Windows 桌面版附帶的工具。若仍顯示「未取得」，請安裝 Codex CLI 並以相同帳號登入，確認終端機可執行 `codex --version` 後再同步。
3. Astra 每 5 分鐘透過 `codex app-server` 的 `account/rateLimits/read` 讀取方案。只列出服務回傳的上限與重設時間。另有點數時獨立顯示，點數不會改變圓環。

Codex 方案限制與一般 ChatGPT 聊天限制分開計算。如果選擇「ChatGPT 網頁 · Chrome」，則只會顯示網頁用量面板實際提供的百分比。介面沒有數字時會顯示等待狀態。

### 連接 Gemini 網頁版

1. 在 Astra 的 Gemini 卡片選「Gemini 網頁 · Chrome」，按「連接 Chrome」，然後按「複製擴充功能資料夾路徑」。
2. 在 Chrome 網址列輸入 `chrome://extensions`，開啟「開發人員模式」，按「載入未封裝項目」。將剛才的路徑貼到資料夾選擇視窗並選取。回到 Astra 按「套用」。
3. 重新整理已登入的 Gemini 分頁，打開「用量限制」。Astra 會把「已使用」換算成「剩餘」，分別列出目前用量和每週上限。例如已使用 18% 會顯示剩餘 82%。
4. 網頁有變動時會自動同步。在專用的 Gemini 用量分頁點選 Chrome 工具列上的 Astra，可立即讀取。符合條件的頁面還能勾選「背景每 5 分鐘重整這個用量分頁」。這只對該分頁有效，且只在背景、網址包含 usage、找到用量且沒有輸入表單時重整。Chrome 休眠可能延後更新。

擴充功能只能讀取已呈現的用量。關閉分頁後會保留最後一次同步值，超過一小時或到達重設時間後會停用過期數據。若無法辨認面板，請檢查擴充功能是否已啟用、重新整理用量頁，再點擴充功能的「讀取目前分頁」。網站改版或其他語言可能影響辨識。目前優先支援繁體中文。多個帳號共用時，每個服務只保留最近一次同步的數值。

### 其他來源及隱私

- **Gemini CLI** 可改選「Gemini CLI · 本機同步」。需要 Node.js 22 以上、以 Google 帳號登入的 Gemini CLI 及核心套件。若缺少核心模組，可執行 `npm install -g @google/gemini-cli-core@0.74.1`。這些是 Code Assist 各模型的限制，每 5 分鐘更新，和 Gemini 網頁方案分開。
- **本機資料** 保留在 `%LOCALAPPDATA%\GPT-DESKPET\Astra`。網頁同步只儲存來源、方案、額度項目、百分比、點數和時間，使用原生訊息傳輸，不開網路連接埠。擴充功能僅匹配 `gemini.google.com` 及 `chatgpt.com`，不要求 Cookie 權限，不傳送對話或筆記。CLI 同步採用工具既有的登入狀態。
- **解除 Chrome 連接** 可在額度卡選 Chrome 後按「中斷連接」。這會移除目前使用者的 `HKCU\Software\Google\Chrome\NativeMessagingHosts\org.gptdeskpet.astra` 登記及兩個網站的快取。到 `chrome://extensions` 可移除擴充功能。更新 Astra 後請到同一頁重新載入擴充功能。

## 開發

使用 Python 3.12 或 3.13（64 位元）。Windows PowerShell 在專案目錄執行

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m astra
```

在已啟用的虛擬環境中，使用下列指令測試與打包。

```console
python -m pip install pytest pyinstaller pillow
python -m pytest -q
node --test tests/readings.test.cjs
python -m astra --smoke-test
python tools/package.py
```

沒有顯示器的 Linux 環境可為啟動測試設定 `QT_QPA_PLATFORM=offscreen`。Chrome 本機連接功能需使用打包後的 Windows 版本。Windows 建置輸出為 `dist/Astra`。GitHub Actions 在 Windows 啟動打包好的程式，並以獨立 Chromium 設定檔和模擬用量頁檢查擴充功能，正式的版本標籤通過檢查後才會上傳 ZIP 至 Releases。

## 版本紀錄

| 版本 | 功能 |
| --- | --- |
| v0.7.0 | 本機 Codex 點數與方案、Chrome 用量同步、分項重設時間，移除手動百分比 |
| v0.6.0 | 灰階膠囊、圓角提示框及單色額度卡 |
| v0.5.1 | 修正額度來源切換後說明文字被截斷的問題 |
| v0.5.0 | Windows 免安裝版、右側收納動畫及還原 |
| v0.4.0 | 可選的 Codex 和 Gemini CLI 方案同步 |
| v0.3.0 | 本機記事本、手動額度、右側雙圓環 |
| v0.2.0 | 透明置頂、隨機對話、拖曳和甩動 |
| v0.1.0 | 10 張 1254 × 1254 透明素材 |

OpenAI、Gemini 圖示來自 [LobeHub](https://github.com/lobehub/lobe-icons) 的 `@lobehub/icons-static-svg` 1.107.0，採用 [MIT 授權](assets/icons/LICENSE)。品牌權利歸各品牌所有。另見 [Qt 與套件說明](licenses/README.md)。
