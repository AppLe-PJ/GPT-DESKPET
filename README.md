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
