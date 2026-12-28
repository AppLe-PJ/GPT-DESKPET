"""Web usage and CLI limits have separate sources, reset windows and freshness."""

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import time

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from . import browser
from .providers import AUTO, Fetch

SERVICES = {"openai": "ChatGPT", "gemini": "Gemini"}
WEB_TTL = 3600
ACTIVE_INTERVAL = 60
IDLE_INTERVAL = 300
HOVER_INTERVAL = 15
STALE_TTL = 1800


def idle_seconds():
    """Time since Windows last saw input. No hooks or input contents."""
    if sys.platform != "win32":
        return 0
    import ctypes

    info = (ctypes.c_uint32 * 2)(8, 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount() - info[1]) & 0xFFFFFFFF) / 1000


def stamp(epoch):
    return datetime.fromtimestamp(epoch).strftime("%m/%d %H:%M")


def percent(value):
    return f"{value:g}%"


@dataclass(frozen=True)
class Reading:
    title: str
    remaining: float | None
    subtitle: str
    detail: str
    rows: tuple = ()
    plan: str = ""
    points: str = ""
    resets: int | None = None
    expires: int = 0
    stale: bool = False

    @property
    def label(self):
        if self.remaining is None:
            return self.subtitle
        if self.stale:
            return f"上次 {percent(self.remaining)}"
        prefix = "最低剩餘" if len(self.rows) > 1 else "剩餘"
        return f"{prefix} {percent(self.remaining)}"


def limits(title, rows, at, source, info, warning=""):
    valid = tuple(row for row in rows if not row[2] or row[2] > time())
    if not valid:
        return Reading(title, None, "待更新", "額度已重設，請重新整理用量頁面。")
    detail = f"{source} · {stamp(at)} 更新"
    if len(valid) < len(rows):
        detail += " · 部分已到期"
    if warning:
        detail = f"上次 {stamp(at)} · {warning}"
    expiry = info.get("expires", 0)
    expired = bool(expiry and expiry <= time())
    return Reading(
        title,
        min(row[1] for row in valid),
        "",
        detail,
        valid,
        info.get("plan", ""),
        info.get("points", ""),
        None if expired else info.get("resets"),
        0 if expired else expiry,
        bool(warning),
    )


class Quotas(QObject):
    changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.folder = Path(settings.fileName()).parent
        self.jobs = {}
        self.session = None
        self.snapshots = {}
        self.web = {}
        self.attempts = {}
        self.failures = {}
        self.closed = False
        self.timer = QTimer(self, interval=5000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.tick()

    def is_auto(self, key):
        return self.settings.value(f"auto/{key}", False, type=bool)

    def web_product(self, key):
        if key == "gemini":
            return "gemini"
        value = self.settings.value("web/openai", "")
        return value if value in ("codex", "chatgpt") else "openai"

    def prefer_local(self, key):
        return self.is_auto(key) or (
            key == "openai" and not self.settings.contains("auto/openai") and not self.web.get(key)
        )

    def enable_auto(self, key):
        self.settings.setValue(f"auto/{key}", True)
        self.settings.sync()
        self.request(key)

    def use_browser(self, key, product=None):
        self.settings.setValue(f"auto/{key}", False)
        if key == "openai" and product in ("codex", "chatgpt"):
            self.settings.setValue("web/openai", product)
        self.settings.sync()
        job = self.jobs.pop(key, None)
        if key == "openai" and self.session is not None:
            job, self.session = self.session, None
        if job is not None and not job.completed:
            job.stop()
        self.clear(key)
        self.tick()

    def clear(self, key):
        self.snapshots.pop(key, None)
        self.attempts.pop(key, None)
        self.failures.pop(key, None)

    def request(self, key):
        if self.closed or key in self.jobs or not self.is_auto(key):
            return
        self.attempts[key] = time()
        if key == "openai" and self.session is not None and not self.session.completed:
            self.jobs[key] = self.session
            self.session.poll()
        else:
            job = Fetch(key, self)
            self.jobs[key] = job
            job.done.connect(self.received)
            if key == "openai":
                self.session = job
                job.updated.connect(self.pushed)
                job.invalidated.connect(self.account_changed)
            job.start()
        self.changed.emit()

    def account_changed(self):
        if self.closed or self.sender() is not self.session:
            return
        self.clear("openai")
        self.jobs["openai"] = self.session
        self.attempts["openai"] = time()
        self.changed.emit()

    def pushed(self, key, rows, info):
        if self.closed or self.sender() is not self.session or not self.is_auto(key):
            return
        # A notification doesn't complete a pending RPC or postpone periodic reconciliation.
        self.snapshots[key] = (rows, "", time(), info)
        self.failures.pop(key, None)
        self.changed.emit()

    def received(self, key, rows, error, info=None):
        if self.closed or (self.sender() is not None and self.sender() is not self.jobs.get(key)):
            return
        self.jobs.pop(key, None)
        now = time()
        self.attempts[key] = now
        info = info or {}
        old = self.snapshots.get(key)
        if error:
            self.failures[key] = min(5, self.failures.get(key, 0) + 1)
        else:
            self.failures.pop(key, None)
        if error and info.get("transient") and old and old[0] and now - old[2] < STALE_TTL:
            self.snapshots[key] = (old[0], error, old[2], old[3])
        else:
            self.snapshots[key] = (rows, error, now, info)
        self.changed.emit()

    def viewed(self, key):
        if self.closed:
            return
        if not self.is_auto(key):
            self.refresh_web(key)
            self.changed.emit()
            return
        now = time()
        last = self.attempts.get(key, 0)
        stamp_at = self.snapshots.get(key, ([], "", 0, {}))[2]
        if key == "openai" and now - max(last, stamp_at) >= HOVER_INTERVAL and key not in self.failures:
            self.request(key)

    def refresh_web(self, key):
        product = self.web_product(key)
        data = browser.load(self.folder, product)
        if product == "openai" and data:
            # Pin the first product when migrating an unqualified 0.7 web preference.
            self.settings.setValue("web/openai", data["product"])
        self.web[key] = data

    def tick(self):
        if self.closed:
            return
        now = time()
        for key in SERVICES:
            if not self.is_auto(key):
                self.refresh_web(key)
                continue
            if key in self.jobs:
                continue
            rows, _, _, info = self.snapshots.get(key, ([], "", 0, {}))
            expired = any(r[2] and r[2] <= now for r in rows)
            expiry = info.get("expires", 0)
            expired |= bool(expiry and expiry <= now)
            last = self.attempts.get(key, 0)
            interval = IDLE_INTERVAL
            if key == "openai" and idle_seconds() < IDLE_INTERVAL:
                interval = ACTIVE_INTERVAL
            if key in self.failures:
                interval = min(30 * 2 ** (self.failures[key] - 1), IDLE_INTERVAL)
            elif expired and now - last >= 5:
                interval = 0
            if not last or now < last or now - last >= interval:
                self.request(key)
        interval = 2500 if browser.registered(self.folder) else 5000
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)
        self.changed.emit()

    def automatic(self, key):
        title = AUTO[key]
        if key in self.jobs and key not in self.snapshots:
            return Reading(title, None, "更新中…", "正在讀取方案限制")
        rows, error, at, info = self.snapshots.get(key, ([], "請重新整理。", 0, {}))
        if not rows or (error and time() - at >= STALE_TTL):
            return Reading(title, None, "未取得", error or "資料已到期")
        return limits(title, rows, at, "本機" if key == "openai" else "CLI", info, error)

    def shutdown(self):
        self.closed = True
        self.timer.stop()
        for job in self.findChildren(Fetch):
            job.stop()
        for proc in self.findChildren(QProcess):
            if proc.state() != QProcess.NotRunning:
                proc.waitForFinished(300)
                if proc.state() != QProcess.NotRunning:
                    proc.kill()
                    proc.waitForFinished(1000)
        self.jobs.clear()
        self.session = None

    def read(self, key):
        if self.is_auto(key):
            return self.automatic(key)
        data = self.web.get(key)
        if not data:
            if self.prefer_local(key):
                return Reading("Codex", None, "連接 Codex", "雙擊 Astra，點選額度卡即可連接。")
            product = browser.PRODUCTS.get(self.web_product(key), SERVICES[key])
            if browser.registered(self.folder):
                return Reading(product, None, "等待網頁", "請在 Chrome 打開用量限制面板。")
            return Reading(product, None, "連接 Chrome", "雙擊 Astra，點選額度卡即可設定。")
        title = browser.PRODUCTS[data["product"]]
        if time() - data["at"] >= WEB_TTL:
            return Reading(title, None, "待更新", "請重新整理 Chrome 用量頁面。")
        rows = [(browser.WINDOWS[r["kind"]], r["remaining"], r["reset"]) for r in data["rows"]]
        return limits(title, rows, data["at"], "Chrome", data)
