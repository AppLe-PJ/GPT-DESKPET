# Astra · 白龍娘桌寵

<img src="assets/astra/idle.png" alt="待機的 Astra" width="148"> <img src="assets/astra/surprised.png" alt="驚訝" width="148"> <img src="assets/astra/dizzy.png" alt="暈眩" width="148">

Astra 會待在桌面最上層。可以拖著她到處走、跟她說話，也可以讓她縮到右側，只留下兩個方案額度圓環。

## 半身桌寵試用版 · 0.8.2+desk.2

<img src="docs/Astra-desk.gif" width="300" alt="Astra 右手小幅移動滑鼠，左手輕敲鍵盤">

此功能在 `preview/desk-mode` 分支，正式版 v0.8.2 保持原樣。登入 GitHub，從[試用版 Windows 建置](https://github.com/AppLe-PJ/GPT-DESKPET/actions/workflows/windows.yml?query=branch%3Apreview%2Fdesk-mode+is%3Asuccess)打開最近一次成功的執行記錄，到 **Artifacts** 下載 **Astra-Windows-x64**。先結束舊版，解壓縮到新的資料夾再執行 `Astra.exe`。兩版共用本機筆記與設定。

右鍵點 Astra，選 **半身模式** 切換成坐在桌前的造型。她會保持安靜，只有手部動作和輕微呼吸。打字時左手會敲鍵盤，畫面左側的右手會跟著滑鼠小幅移動並回應左右鍵。雙擊仍可開啟隨手記、查看工作狀態及瀏覽表情集，切回全身後可試播台詞。

- **移動到右下角** 會把 Astra 移到目前螢幕的工作區右下角，避開工作列。可直接拖走，兩種模式拖曳時都不會旋轉或縮小。上版已固定的 Astra 更新後會在原位解除固定。
- **隨手記** 開啟時跟著 Astra。拖動筆記的標題列即可分開擺放，關閉再開會重新跟隨。
- **額度膠囊** 每次收起或以收起狀態啟動，都會出現在右側中央。拖曳任一圖示可暫時移動整顆膠囊，單擊會在原位展開 Astra。

動圖以模擬輸入示範。只有在半身模式展開且未拖曳時，Astra 才會讀取目前游標位置、滑鼠左右鍵狀態，並接收 Windows 鍵盤活動通知。她不讀取按鍵代碼或輸入文字，不保存或傳送輸入紀錄。密集的通知會合併成連續敲擊動畫。若 Windows 不允許註冊背景通知，則只有在 Astra 視窗內打字才會有反應。

## Windows 10／11 x64

[下載正式版 Windows 程式](https://github.com/AppLe-PJ/GPT-DESKPET/releases/latest/download/Astra-Windows-x64.zip) · [歷史版本](https://github.com/AppLe-PJ/GPT-DESKPET/tags)

1. 完整解壓縮 `Astra-Windows-x64.zip`。請將 `Astra.exe`、`Chrome` 與 `_internal` 保留在同一資料夾。
2. 執行 `Astra.exe`，首次啟動會出現在桌面右下方。不需另外安裝 Python。此版本未使用程式碼簽章。
3. 雙擊桌寵，按 Codex 或 Gemini 卡片選擇額度來源。沒有設定時顯示虛線圈。

| 操作 | 效果 |
| --- | --- |
| 單擊 | 全身模式會換一種心情，說一句話 |
| 按住或拖曳 | 平移 Astra，放開後記住桌面位置 |
| 快速來回拖曳 | 全身模式會暫時變成蚊香眼 |
| 雙擊 | 開啟或關閉隨手記。可拖動標題移動記事本 |
| 隨手記標題列的「預覽」 | 切換表情及台詞，全身模式可按「試播」讓 Astra 示範 |
| 右鍵 | 切換半身模式、移動到右下角、切換記事本、收起、調整大小或結束 |
| 點桌寵上方的箭頭，或隨手記的「收起」 | 縮到當前螢幕的右側中央 |
| 移到右側圓環上 | 查看剩餘比例、資料來源和重設資訊 |
| 點右側任一圖示 | 在原來的位置展開 Astra |

筆記自動保存在本機，也可按 Ctrl+S。Windows 預設資料夾為 `%LOCALAPPDATA%\GPT-DESKPET\Astra`。其中 `note.txt` 是 UTF-8 純文字，沒有加密或上傳。更換版本前請先結束舊版。

灰階視窗使用粉圓（Huninn）與 Nunito，字體隨程式載入，無須自行安裝。下圖使用測試資料示範。

## 預覽表情與台詞

雙擊 Astra，在隨手記標題列按「預覽」。點下方縮圖選擇表情，用台詞兩側的箭頭換句子。全身模式下按「試播」或點上方大圖，桌面上的 Astra 就會做出相同表情、說出這句話。待機會安靜地收起對話泡泡。

表情集收錄 10 種表情、32 句台詞，包含單擊、落地、暈眩與工作反應。無需連接 Codex。按「返回」或 Esc 回到原本的筆記，內容與游標位置會保留。

![表情集與桌面試播](docs/Astra-gallery.png)

收起後，灰階額度膠囊會停在目前螢幕可用範圍的**右側中央**。尺寸為 44 × 124。移到任一圓環上才會顯示數字，點一下就能在原來的位置展開 Astra。

![右側中央的額度膠囊](docs/Astra-slim.png)

## 觀察 Codex 工作

1. 雙擊 Astra，在「Codex 工作」按「選擇專案」。想先看表情，可以按「試播反應」，不需要連線或開啟 Codex。
2. 在對話框按「選擇專案」，選取本機 Codex 的工作目錄。接著在同一個資料夾開一輪新任務，例如請 Codex 執行專案現有的測試。
3. 隨手記會顯示專案名、任務與最近一批測試的狀態。移到狀態上可看事件時間。「本輪結束 · 測試失敗」表示 Codex 已結束這輪工作，測試的結束碼仍為非零。無法確認結束碼會顯示「結果未知」。收起或拖曳 Astra 時不插話。
4. 用「管理」更換專案或停止觀察。關閉隨手記會保留觀察，結束 Astra 後會停止。下次啟動需要重新選擇。

![試播時的 Astra 與測試失敗反應](docs/Astra-work-preview.png)

### 資料來源與限制

- **只在選擇專案後啟用。** Astra 約每 1.5 秒在背景比對本機 `%CODEX_HOME%\sessions`（預設 `%USERPROFILE%\.codex\sessions`）近期 `rollout-*.jsonl` 檔頭的工作目錄。選擇與 `session_meta.cwd` 完全相同的資料夾，子資料夾、其他 worktree 和遠端或雲端環境要分開看待。
- 工作紀錄包含對話、指令和工具輸出。觀察器只針對相符目錄解析啟用後的任務事件、測試呼叫與回傳狀態。程式不保存或傳送這些紀錄，不會執行紀錄內指令、修改專案或更動 Codex 設定。這項功能獨立於方案額度同步。
- 只查最近 7 天日期資料夾內、啟用後有更新的 12 份最新紀錄。多個工作階段顯示最近的事件。為限制讀取量，每個檔案單次最多處理末尾 1 MiB，每行最多 256 KiB。若舊對話沒有反應，可在原專案開新對話。沒有本機紀錄、檔案寫入延遲、過大的事件或 Codex 改版都可能漏掉事件。
- 依可辨識的獨立測試指令與結束碼判斷，例如 `python -m pytest`、`python -m unittest`、`npm test`、`node --test`、`go test` 和 `dotnet test`。零代表該指令成功，非零也可能是環境或工具錯誤。自訂腳本、串接指令、一般終端機與 GitHub Actions 的測試可能無法辨識。不從對話、用量或輸出文字推測測試結果。

## 方案剩餘額度

雙擊 Astra 再點額度卡即可選擇資料來源。圓環呈現各項有效上限中最低的剩餘百分比。滑鼠移上會列出各項數值、重設時間及最後更新時間。多個來源不會混算。虛線圈表示尚未取得可用的額度，實心底圈沒有深色弧線則表示剩餘 0%。

### 連接 Codex 桌面版

1. 在本機 Codex 登入你的 ChatGPT 帳號。按左邊的卡片，選「Codex · 本機同步」，按「同步額度」。
2. Astra 先尋找已安裝的 Codex CLI，找不到時會嘗試 Windows 桌面版附帶的工具。若仍顯示「未取得」，請安裝 Codex CLI 並以相同帳號登入，確認終端機可執行 `codex --version` 後再同步。
3. 將滑鼠移到額度卡或側邊圓環，即可查看各項上限、重設時間及最後更新。點數和可用重置券另外列出，服務提供明細時會顯示最近到期時間。Astra 不會使用重置券。
4. 重新選「同步額度」可手動查詢。切換成網頁來源或結束 Astra 時會關閉本機同步程序。

#### 數字多久更新

本機同步會維持一條 Codex app-server 連線。收到 `account/rateLimits/updated` 通知時會立即更新。其他裝置或其他 Codex 程序的用量不一定會傳到這條連線，因此 Astra 也會透過 `account/rateLimits/read` 定期核對。

- 平時約每分鐘核對一次。Windows 連續 5 分鐘沒有輸入後，改為約每 5 分鐘一次。只查詢閒置秒數。
- 打開隨手記或移入 Codex 圓環時，若距離上次更新已有 15 秒，會提前核對。查詢中及失敗後的自動重試等待期內不重複發送。
- 暫時斷線時以虛線弧和「上次」標示舊值，最多保留至上次成功後 30 分鐘。自動重試間隔從 30 秒逐步增加至 5 分鐘。已到重設時間的數值會隱藏。若收到帳號變更通知或確認需要重新登入，會清掉舊值。
- 僅在本機記憶體中保存 CLI 結果。未提供的欄位不推算。若連線工具缺少通知支援，仍能透過定時查詢更新。

#### 選用 Chrome 網頁資料

左側額度卡也能選「ChatGPT 網頁 · Chrome」或「Codex 網頁 · Chrome」。這兩個來源各自儲存，請選擇與你正在查看的面板相符的來源，再依下方步驟連接 Chrome。從 0.7 升級會沿用最近一筆網頁資料的來源，必要時可手動切換。擴充功能只能讀取網頁已顯示的百分比，沒有數字時會顯示等待狀態。

### 連接 Gemini 網頁版

1. 在 Astra 的 Gemini 卡片選「Gemini 網頁 · Chrome」，按「連接 Chrome」，然後按「複製擴充功能資料夾路徑」。
2. 在 Chrome 網址列輸入 `chrome://extensions`，開啟「開發人員模式」，按「載入未封裝項目」。將剛才的路徑貼到資料夾選擇視窗並選取。回到 Astra 按「套用」。
3. 重新整理已登入的 Gemini 分頁，打開「用量限制」。Astra 會把「已使用」換算成「剩餘」，分別列出目前用量和每週上限。例如已使用 18% 會顯示剩餘 82%。
4. 網頁有變動時會自動同步。在專用的 Gemini 用量分頁點選 Chrome 工具列上的 Astra，可立即讀取。符合條件的頁面還能勾選「背景每 5 分鐘重整這個用量分頁」。這只對該分頁有效，且只在背景、網址包含 usage、找到用量且沒有輸入表單時重整。Chrome 休眠可能延後更新。

擴充功能只能讀取已呈現的用量。關閉分頁後會保留最後一次同步值，超過一小時或到達重設時間後會停用過期數據。若無法辨認面板，請檢查擴充功能是否已啟用、重新整理用量頁，再點擴充功能的「讀取目前分頁」。網站改版或其他語言可能影響辨識。目前優先支援繁體中文。多個帳號共用時，每個網頁來源只保留最近一次同步的數值。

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
| v0.8.2 | 表情集收錄 10 種表情和 32 句台詞、右側中央細長膠囊、選用本機 Codex 專案觀察與工作反應 |
| v0.8.1 | 內建粉圓與 Nunito 字體，改善 Windows 文字彩邊，統一灰階視窗並置中收起箭頭 |
| v0.8.0 | Codex 額度通知、閒置與懸停更新、斷線保留、重置券資訊、區分 ChatGPT 與 Codex 網頁來源 |
| v0.7.0 | 本機 Codex 點數與方案、Chrome 用量同步、分項重設時間，移除手動百分比 |
| v0.6.0 | 灰階膠囊、圓角提示框及單色額度卡 |
| v0.5.1 | 修正額度來源切換後說明文字被截斷的問題 |
| v0.5.0 | Windows 免安裝版、右側收納動畫及還原 |
| v0.4.0 | 可選的 Codex 和 Gemini CLI 方案同步 |
| v0.3.0 | 本機記事本、手動額度、右側雙圓環 |
| v0.2.0 | 透明置頂、隨機對話、拖曳和甩動 |
| v0.1.0 | 10 張 1254 × 1254 透明素材 |

OpenAI、Gemini 圖示來自 [LobeHub](https://github.com/lobehub/lobe-icons) 的 `@lobehub/icons-static-svg` 1.107.0，採用 [MIT 授權](assets/icons/LICENSE)。品牌權利歸各品牌所有。另見 [Qt 與套件說明](licenses/README.md)。
