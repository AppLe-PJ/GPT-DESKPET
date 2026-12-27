# Astra · 白龍娘桌寵

<img src="assets/astra/idle.png" alt="Astra" width="212">

## v0.1.0

此版本收錄待機及九種心情的透明 PNG，尺寸為 1254 × 1254。驚訝時的驚嘆號已向左外傾。

## v0.2.0 · 透明桌寵

安裝 Python 3.12 或 3.13（64 位元）後，Windows PowerShell 在專案目錄執行

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m astra
```

- 點一下會切換心情與台詞。按住或拖曳可以拎起 Astra。
- 快速來回晃動後放開，Astra 會暈一下。放下後會記住桌面位置。
- 按右鍵可以調整大小或結束程式。

開發測試使用 `python -m pip install pytest` 及 `python -m pytest`。

## v0.3.0 · 隨手記與右側圓環

- 雙擊 Astra 開啟或關閉隨手記，拖動標題可移動視窗。內容會在本機自動儲存，亦可按 Ctrl+S。
- 在隨手記按 ChatGPT 或 Gemini 卡片，輸入方案剩餘百分比及選填的重設時間。記錄過期即顯示「待更新」。
- 在 Astra 上按右鍵選「收起到右側」，或按隨手記的「收起」。右側會留下兩個圖示，圓環表示剩餘比例。虛線代表未設定。滑鼠移上可查看數字，按一下圖示復原。
- Windows 資料位在 `%LOCALAPPDATA%\GPT-DESKPET\Astra`。筆記是 UTF-8 純文字，沒有加密或上傳。

OpenAI、Gemini 品牌圖示來自 [LobeHub](https://github.com/lobehub/lobe-icons) 的 `@lobehub/icons-static-svg` 1.107.0，採用 [MIT 授權](assets/icons/LICENSE)。品牌權利歸各品牌所有。

## v0.4.0 · 選用方案同步

雙擊桌寵，點任一張額度卡，在來源清單切換自動模式，按「同步額度」。先在本機登入對應的 CLI，Astra 不要求輸入密碼、Cookie 或 API 金鑰。選用自動模式後每五分鐘透過該工具的登入狀態查詢，可隨時切回手動。

- **Codex** 使用已安裝的 `codex app-server` 讀取 `account/rateLimits/read`，顯示回傳的時段及每週限制。需使用 ChatGPT 帳號登入 Codex CLI。
- **Gemini CLI** 使用 Node.js 22 或以上，以及以 Google 帳號登入的 Gemini CLI。若安裝的 CLI 沒有獨立核心模組，在終端機執行 `npm install -g @google/gemini-cli-core@0.74.1`，再重新選同步。此模式使用 Google CLI 核心的 Code Assist 配額查詢，依模型分開顯示。介面可能隨 CLI 版本變更。
- 若有多項限制，圓環顯示其中最低的剩餘比例。滑鼠移到卡片或圓環上看各項比例與重設時間。未登入、無法連線或查不到時不推算數字。
- 以上為各 CLI 的限制，不代表網頁版 ChatGPT 或 Gemini 的一般對話額度，也不代表 API 點數。對話方案可手動記錄。

### 自行打包

在 Windows x64 使用 Python 3.12 安裝 requirements.txt 後執行 `python -m pip install pyinstaller pillow`、`python tools/package.py`。保留整個 `dist/Astra` 資料夾，啟動 `Astra.exe`。使用 `Astra.exe --smoke-test` 可在隔離的暫存目錄檢查圖示、筆記讀寫和側欄還原。
