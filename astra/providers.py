"""Opt-in CLI quota reads. Quota providers never open authentication or conversation files."""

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


def reset_credits(result):
    """Keep only the count and nearest known expiry. Never retain redemption IDs."""
    summary = result.get("rateLimitResetCredits")
    if not isinstance(summary, dict):
        return {}
    count = summary.get("availableCount")
    if type(count) is not int or count < 0:
        return {}
    details = summary.get("credits")
    expires = []
    if count and isinstance(details, list):
        for entry in details:
            if not isinstance(entry, dict) or entry.get("status") != "available":
                continue
            at = entry.get("expiresAt")
            if type(at) is int and 0 < at <= 32_503_680_000:
                expires.append(at)
    return {"resets": count, "expires": min(expires, default=0)}


def codex_info(result):
    pool = codex_pool(result)
    credits = pool.get("credits") or {}
    points = str(credits.get("balance", ""))
    if credits.get("unlimited") or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]+)?", points):
        points = ""
    elif "." in points:
        points = points.rstrip("0").rstrip(".")
    plan = str(pool.get("planType", "")).title()
    return {"plan": plan if plan in PLANS else "", "points": points, **reset_credits(result)}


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
    """Bounded one-shot Gemini request or reusable, read-only Codex stdio session."""

    done = Signal(str, list, str, dict)
    updated = Signal(str, list, dict)
    invalidated = Signal()

    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key = key
        self.completed = False
        self.ready = False
        self.sequence = 1
        self.pending = None
        self.info = {}
        self.windows = {}
        self.process = QProcess(self)
        self.process.setStandardErrorFile(QProcess.nullDevice())
        self.process.started.connect(self.initialize)
        self.process.readyReadStandardOutput.connect(self.lines)
        self.process.finished.connect(self.exited)
        self.process.errorOccurred.connect(self.failed)
        self.timeout = QTimer(self, interval=20000, singleShot=True)
        self.timeout.timeout.connect(lambda: self.fail("連線逾時", transient=True))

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
            self.fail("找不到 Codex CLI，請確認已安裝。" if self.key == "openai" else AUTH_HINTS[self.key])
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

    def poll(self):
        if self.completed or not self.ready or self.pending is not None:
            return
        self.sequence += 1
        self.stream_rows = None
        self.pending = self.sequence
        self.timeout.start()
        self.send({"id": self.pending, "method": "account/rateLimits/read", "params": {}})

    def lines(self):
        while not self.completed and self.process.canReadLine():
            try:
                obj = json.loads(bytes(self.process.readLine()))
                if not isinstance(obj, dict):
                    continue
                if self.key == "gemini":
                    if "buckets" in obj:
                        self.accept(gemini_limits(obj), {})
                else:
                    self.codex_message(obj)
            except (TypeError, ValueError, AttributeError, OSError, OverflowError, RecursionError):
                continue

    def codex_message(self, obj):
        if self.completed:
            return
        method = obj.get("method")
        if method == "account/updated" and self.ready:
            # Drop data before asking again. Reject the previous in-flight reply.
            self.pending = None
            self.info = {}
            self.windows.clear()
            self.invalidated.emit()
            self.poll()
            return
        if method == "account/rateLimits/updated" and self.ready:
            params = obj.get("params") or {}
            pool = codex_pool(params)
            if not pool:
                return
            if not self.active(codex_limits(params)):
                return
            # Omitted windows remain valid until reset. An explicit null removes a window.
            self.windows.update(self.window_values(pool))
            rows = self.active(codex_limits({"rateLimits": self.windows}))
            info = codex_info(params)
            for key, field in (("plan", "planType"), ("points", "credits")):
                if field not in pool:
                    info[key] = self.info.get(key, "")
            if "rateLimitResetCredits" not in params:
                info.update({k: self.info[k] for k in ("resets", "expires") if k in self.info})
            self.info = info
            if self.pending is not None:
                self.stream_rows = rows
            self.updated.emit(self.key, rows, info)
            return
        expected = self.pending if self.ready else 1
        if expected is None or obj.get("id") != expected:
            return
        if "error" in obj:
            error = obj.get("error") or {}
            message = str(error.get("message", "")).lower()
            if any(word in message for word in (
                "authentication", "unauthorized", "login", "sign in", "not logged",
                "api key", "401", "403", "expired token", "invalid token", "unauthenticated",
            )):
                self.fail(AUTH_HINTS[self.key])
            else:
                self.fail("暫時無法讀取 Codex 額度", transient=True)
            return
        if not isinstance(obj.get("result"), dict):
            return
        if not self.ready:
            self.ready = True
            self.send({"method": "initialized", "params": {}})
            self.poll()
            return
        result = obj["result"]
        info = codex_info(result)
        rows = codex_limits(result)
        if self.stream_rows is not None:
            # A slower request must not roll back newer usage from this connection.
            rows = self.stream_rows
            self.stream_rows = None
        else:
            self.windows = self.window_values(codex_pool(result))
        self.accept(rows, info)

    @staticmethod
    def window_values(pool):
        values = {}
        for name in ("primary", "secondary"):
            if name not in pool:
                continue
            window = pool[name]
            if window is None:
                values[name] = None
            elif isinstance(window, dict) and _percent(window.get("usedPercent"), 100):
                values[name] = {k: window[k] for k in ("usedPercent", "windowDurationMins", "resetsAt")
                                if type(window.get(k)) in (int, float)}
        return values

    @staticmethod
    def active(rows):
        return [row for row in rows if not row[2] or row[2] > time()]

    def accept(self, rows, info):
        rows = self.active(rows)
        if not rows:
            self.fail("未取得有效的方案限制。")
            return
        self.pending = None
        self.timeout.stop()
        self.info = info
        if self.key != "openai":
            self.stop()
        self.done.emit(self.key, rows, "", info)

    def failed(self, *_):
        if self.completed:
            return
        if self.ready and self.pending is None:
            # Some older servers exit after a reply. Restart on the next scheduled read.
            self.stop()
        elif self.key == "openai" and self.ready:
            self.fail("Codex 連線中斷", transient=True)
        else:
            self.fail(AUTH_HINTS[self.key])

    def fail(self, message, transient=False):
        if self.completed:
            return
        self.stop()
        self.done.emit(self.key, [], message, {"transient": transient})

    def stop(self):
        if self.completed:
            return
        self.completed = True
        self.timeout.stop()
        if hasattr(self, "lookup") and self.lookup.state() != QProcess.NotRunning:
            self.lookup.kill()
        if self.process.state() != QProcess.NotRunning:
            self.process.closeWriteChannel()
            self.timeout.singleShot(1500, self.process, self.process.kill)
        else:
            self.deleteLater()

    def exited(self, *_):
        self.lines()
        self.failed()
        self.deleteLater()
