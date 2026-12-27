"""Opt-in CLI quota reads. The app never opens authentication or conversation files."""

import json
import math
import os
import shutil
from datetime import datetime
from pathlib import Path
from time import time

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from . import __version__

AUTO = {"openai": "Codex", "gemini": "Gemini CLI"}
AUTH_HINTS = {
    "openai": "請確認已安裝 Codex CLI，並以 ChatGPT 登入。",
    "gemini": "請確認已安裝 Node.js、Gemini CLI 核心套件，並使用 Google 帳號登入 CLI。",
}


def _percent(value, scale):
    return type(value) in (int, float) and 0 <= value <= scale and math.isfinite(value)


def codex_limits(result):
    """Return the actual windows. Do not treat the code-review pool as ordinary usage."""
    pools = result.get("rateLimitsByLimitId") or {}
    pool = pools.get("codex") or result.get("rateLimits") or {}
    if pool.get("limitId") not in (None, "codex"):
        return []
    rows = []
    for key, default in (("primary", "主要限制"), ("secondary", "其他限制")):
        window = pool.get(key) or {}
        used = window.get("usedPercent")
        if not _percent(used, 100):
            continue
        mins = window.get("windowDurationMins")
        label = default
        if type(mins) is int and mins > 0:
            label = (
                "每週" if mins == 10080 else f"{mins // 60} 小時" if mins % 60 == 0 else f"{mins} 分鐘"
            )
        reset = window.get("resetsAt") or 0
        if type(reset) is int and 0 <= reset <= 32_503_680_000:
            rows.append((label, int(100 - used), reset))
    return rows


def gemini_limits(result):
    rows = []
    for bucket in result.get("buckets") or []:
        name = bucket.get("modelId")
        fraction = bucket.get("remainingFraction")
        if not _percent(fraction, 1) or not isinstance(name, str) or not name.startswith("gemini"):
            continue
        reset = bucket.get("resetTime")
        if reset:
            reset = int(datetime.fromisoformat(reset).timestamp())
        rows.append((name[:40], round(100 * fraction), reset or 0))
    return rows


def _modules():
    """Locate official npm packages under the user's global tool installation."""
    roots = []
    if os.environ.get("APPDATA"):
        roots.append(Path(os.environ["APPDATA"]) / "npm" / "node_modules")
    for program in ("node", "gemini", "codex"):
        exe = shutil.which(program)
        if exe:
            folder = Path(exe).parent
            roots.extend([folder / "node_modules", folder.parent / "lib" / "node_modules"])
    return list(dict.fromkeys(roots))


def command(key):
    node = shutil.which("node")
    if key == "openai":
        codex = shutil.which("codex")
        if codex and Path(codex).suffix.lower() not in (".ps1", ".cmd", ".bat"):
            return [codex, "app-server"]
        if node:
            for root in _modules():
                entry = root / "@openai/codex/bin/codex.js"
                if entry.is_file():
                    return [node, str(entry), "app-server"]
    elif node:
        for root in _modules():
            for base in (root, root / "@google/gemini-cli/node_modules"):
                entry = base / "@google/gemini-cli-core/dist/index.js"
                if entry.is_file():
                    return [node, str(Path(__file__).with_name("gemini.mjs")), str(entry)]
    return None


class Fetch(QObject):
    """One timed, asynchronous read. Never display untrusted CLI output or log credentials."""

    done = Signal(str, list, str)

    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key = key
        self.completed = False
        self.process = QProcess(self)
        self.process.setStandardErrorFile(QProcess.nullDevice())
        self.process.started.connect(self.initialize)
        self.process.readyReadStandardOutput.connect(self.lines)
        self.process.finished.connect(self.exited)
        self.process.errorOccurred.connect(self.failed)
        self.timeout = QTimer(self, interval=20000, singleShot=True)
        self.timeout.timeout.connect(lambda: self.finish([], "連線逾時，請重新整理。"))

    def start(self):
        args = command(self.key)
        if not args:
            self.failed()
            return
        self.timeout.start()
        self.process.start(args[0], args[1:])

    def send(self, payload):
        self.process.write((json.dumps(payload) + "\n").encode())

    def initialize(self):
        if self.key == "openai":
            self.send(
                {
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "clientInfo": {"name": "astra_pet", "version": __version__},
                        "capabilities": {},
                    },
                }
            )

    def lines(self):
        while self.process.canReadLine() and not self.completed:
            try:
                obj = json.loads(bytes(self.process.readLine()))
                if self.key == "gemini":
                    if not isinstance(obj, dict) or "buckets" not in obj:
                        continue
                    rows = gemini_limits(obj)
                elif obj.get("id") == 1 and "result" in obj:
                    self.send({"method": "initialized", "params": {}})
                    self.send(
                        {
                            "id": 2,
                            "method": "account/rateLimits/read",
                            "params": {"excludeResetCreditDetails": True},
                        }
                    )
                    continue
                elif obj.get("id") == 2 and "result" in obj:
                    rows = codex_limits(obj["result"])
                elif obj.get("id") in (1, 2) and "error" in obj:
                    self.failed()
                    return
                else:
                    continue
                active = [r for r in rows if not r[2] or r[2] > time()]
                self.finish(active, "" if active else "未取得有效的方案限制。")
            except (TypeError, ValueError, AttributeError, OSError, OverflowError):
                continue

    def failed(self):
        self.finish([], AUTH_HINTS[self.key])

    def finish(self, rows, message):
        if self.completed:
            return
        self.completed = True
        self.timeout.stop()
        if self.process.state() != QProcess.NotRunning:
            self.process.closeWriteChannel()
            self.timeout.singleShot(1500, self.process, self.process.kill)
        self.done.emit(self.key, rows, message)
        if self.process.state() == QProcess.NotRunning:
            self.deleteLater()

    def exited(self):
        self.lines()
        self.failed()
        self.deleteLater()
