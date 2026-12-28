# Astra · 白龍娘桌寵

<img src="assets/astra/idle.png" alt="待機的 Astra" width="148"> <img src="assets/astra/surprised.png" alt="驚訝" width="148"> <img src="assets/astra/dizzy.png" alt="暈眩" width="148">

Astra 會待在桌面最上層。可以拖著她到處走、跟她說話，也可以讓她縮到右側，只留下兩個方案額度圓環。

## Windows 10／11 x64

[下載最新 Windows 版](https://github.com/AppLe-PJ/GPT-DESKPET/releases/latest/download/Astra-Windows-x64.zip) · [歷史版本](https://github.com/AppLe-PJ/GPT-DESKPET/tags)

1. 完整解壓縮 `Astra-Windows-x64.zip`。不要把 `Astra.exe` 和 `_internal` 資料夾分開。
2. 執行 `Astra.exe`，首次啟動會出現在桌面右下方。不需另外安裝 Python。此版本未使用程式碼簽章。
3. 雙擊桌寵，按 ChatGPT 或 Gemini 卡片選擇額度來源。沒有設定時顯示虛線圈。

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

雙擊 Astra 可在旁邊開啟隨手記。以下畫面的百分比皆為手動輸入的示例。

![Astra 和隨手記](docs/Astra-notes.png)

收起後兩個圖示和圓環會併入右側的灰階膠囊。滑鼠移到圖示上，圓角提示框才會顯示數字。

![收起狀態](docs/Astra-compact.png) ![滑鼠移到 Gemini 圖示上](docs/Astra-dock.png)

## 方案剩餘額度

- **ChatGPT 與 Gemini 對話方案** 預設手動填寫剩餘百分比，可另填重設時間。程式不會推估你的對話次數。記錄過期後顯示「待更新」。
- **Codex 自動同步** 需要安裝 Codex CLI，使用 ChatGPT 帳號登入，並確定在終端機執行 `codex --version` 能找到它。Astra 透過 `codex app-server` 的 `account/rateLimits/read` 讀取回傳的時段及每週限制。
- **Gemini CLI 自動同步** 需要 Node.js 22 或以上，以及以 Google 帳號登入的 Gemini CLI。若 CLI 沒有獨立核心模組，執行 `npm install -g @google/gemini-cli-core@0.74.1` 再同步。這是透過 CLI 核心查詢的 Code Assist 各模型限制，介面可能隨版本變動。

CLI 的額度和網頁版聊天額度、API 點數分開計算。點卡片選「自動」再按「同步額度」，每五分鐘更新一次。多項限制以最低的剩餘比例畫圓環，滑鼠移上可看各項比例。未登入或查詢失敗時顯示「未取得」，不會以零代替。可隨時切回手動。

Astra 不要求你貼上密碼、Cookie 或 API 金鑰。只有選用自動模式時，才會讓本機對應的 CLI 或其 SDK 使用既有登入狀態向服務商查詢。過程不送出對話，不把筆記傳給 CLI。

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
python -m astra --smoke-test
python tools/package.py
```

沒有顯示器的 Linux 環境可為啟動測試設定 `QT_QPA_PLATFORM=offscreen`。Windows 建置輸出為 `dist/Astra`。GitHub Actions 會在 Windows 跑測試並啟動打包好的程式，正式的版本標籤通過檢查後才會上傳 ZIP 至 Releases。

## 版本紀錄

| 版本 | 功能 |
| --- | --- |
| v0.6.0 | 灰階膠囊、圓角提示框及單色額度卡 |
| v0.5.1 | 修正額度來源切換後說明文字被截斷的問題 |
| v0.5.0 | Windows 免安裝版、右側收納動畫及還原 |
| v0.4.0 | 可選的 Codex 和 Gemini CLI 方案同步 |
| v0.3.0 | 本機記事本、手動額度、右側雙圓環 |
| v0.2.0 | 透明置頂、隨機對話、拖曳和甩動 |
| v0.1.0 | 10 張 1254 × 1254 透明素材 |

OpenAI、Gemini 圖示來自 [LobeHub](https://github.com/lobehub/lobe-icons) 的 `@lobehub/icons-static-svg` 1.107.0，採用 [MIT 授權](assets/icons/LICENSE)。品牌權利歸各品牌所有。另見 [Qt 與套件說明](licenses/README.md)。
