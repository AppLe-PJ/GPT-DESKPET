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
