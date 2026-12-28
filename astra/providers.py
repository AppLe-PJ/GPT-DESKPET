"""Opt-in CLI quota reads. The app never opens authentication or conversation files."""

import json
import math
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from time import time

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from . import __version__
from .browser import PLANS

AUTO = {"openai": "Codex", "gemini": "Gemini CLI"}
AUTH_HINTS = {
    "openai": "請確認 Codex 已登入。若桌面版未提供連線工具，請安裝 Codex CLI。",
    "gemini": "請確認已安裝 Node.js、Gemini CLI 核心套件，並使用 Google 帳號登入 CLI。",
}


def _percent(value, scale):
    return type(value) in (int, float) and 0 <= value <= scale and math.isfinite(value)


def codex_pool(result):
    pools = result.get("rateLimitsByLimitId") or {}
    pool = pools.get("codex") or result.get("rateLimits") or {}
    return pool if pool.get("limitId") in (None, "codex") else {}


def codex_info(result):
    pool = codex_pool(result)
    credits = pool.get("credits") or {}
    points = str(credits.get("balance", ""))
    if credits.get("unlimited") or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]+)?", points):
        points = ""
    elif "." in points:
        points = points.rstrip("0").rstrip(".")
    plan = str(pool.get("planType", "")).title()
    return {"plan": plan if plan in PLANS else "", "points": points}


def codex_limits(result):
    """Return the actual windows. Do not treat the code-review pool as ordinary usage."""
    pool = codex_pool(result)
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
                "每週上限"
                if mins == 10080
                else f"{mins // 60} 小時上限"
                if mins % 60 == 0
                else f"{mins} 分鐘上限"
            )
        reset = window.get("resetsAt") or 0
        if type(reset) is int and 0 <= reset <= 32_503_680_000:
            rows.append((label, round(100 - used, 2), reset))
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
        if (
            codex
            and Path(codex).suffix.lower() not in (".ps1", ".cmd", ".bat")
            and Path(codex).parent.name.lower() != "windowsapps"
        ):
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


def bundled_codex(root):
    """Look only in a known installation's resources, never run the desktop GUI itself."""
    for folder in (root / "app" / "resources", root / "resources"):
        for exe in (folder / "codex.exe", folder / "bin" / "codex.exe"):
            if exe.is_file():
                return [str(exe), "app-server"]
    return None


class Fetch(QObject):
    """One timed, asynchronous read. Never display untrusted CLI output or log credentials."""

    done = Signal(str, list, str, dict)

    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key = key
        self.completed = False
        self.info = {}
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
        self.timeout.start()
        if not args and self.key == "openai" and sys.platform == "win32":
            local = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Codex"
            args = bundled_codex(local)
            if not args:
                self.locate_store_app()
                return
        self.launch(args)

    def locate_store_app(self):
        # Use the current user's registered package, without enumerating browser or app profiles.
        path = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        self.lookup = QProcess(self)
        self.lookup.setStandardErrorFile(QProcess.nullDevice())
        self.lookup.errorOccurred.connect(self.failed)
        self.lookup.finished.connect(self.located)
        self.lookup.start(
            str(path),
            [
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                (
                    "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
                    "Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1 -ExpandProperty InstallLocation"
                ),
            ],
        )

    def located(self):
        root = bytes(self.lookup.readAllStandardOutput()).decode("utf-8-sig", errors="replace").strip()
        self.launch(bundled_codex(Path(root)) if root and Path(root).is_absolute() else None)

    def launch(self, args):
        if self.completed:
            return
        if not args:
            self.failed()
            return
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
                    self.info = codex_info(obj["result"])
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
        if hasattr(self, "lookup") and self.lookup.state() != QProcess.NotRunning:
            self.lookup.kill()
        if self.process.state() != QProcess.NotRunning:
            self.process.closeWriteChannel()
            self.timeout.singleShot(1500, self.process, self.process.kill)
        self.done.emit(self.key, rows, message, self.info)
        if self.process.state() == QProcess.NotRunning:
            self.deleteLater()

    def exited(self):
        self.lines()
        self.failed()
        self.deleteLater()
