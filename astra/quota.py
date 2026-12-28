"""Web usage and CLI limits have separate sources, reset windows and freshness."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import time

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from . import browser
from .providers import AUTO, Fetch

SERVICES = {"openai": "ChatGPT", "gemini": "Gemini"}
WEB_TTL = 3600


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

    @property
    def label(self):
        if self.remaining is None:
            return self.subtitle
        prefix = "最低剩餘" if len(self.rows) > 1 else "剩餘"
        return f"{prefix} {percent(self.remaining)}"


def limits(title, rows, at, source, info):
    valid = tuple(row for row in rows if not row[2] or row[2] > time())
    if not valid:
        return Reading(title, None, "待更新", "額度已重設，請重新整理用量頁面。")
    detail = f"{source} · {stamp(at)} 更新"
    if len(valid) < len(rows):
        detail += " · 部分已到期"
    return Reading(
        title,
        min(row[1] for row in valid),
        "",
        detail,
        valid,
        info.get("plan", ""),
        info.get("points", ""),
    )


class Quotas(QObject):
    changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.folder = Path(settings.fileName()).parent
        self.jobs = {}
        self.snapshots = {}
        self.web = {}
        self.timer = QTimer(self, interval=15000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.tick()

    def is_auto(self, key):
        """Legacy auto settings already refer to the opt-in CLI integrations."""
        return self.settings.value(f"auto/{key}", False, type=bool)

    def prefer_local(self, key):
        return self.is_auto(key) or (
            key == "openai" and not self.settings.contains("auto/openai") and not self.web.get(key)
        )

    def enable_auto(self, key):
        self.settings.setValue(f"auto/{key}", True)
        self.settings.sync()
        self.request(key)

    def use_browser(self, key):
        self.settings.setValue(f"auto/{key}", False)
        self.settings.sync()
        self.tick()

    def request(self, key):
        if key not in self.jobs:
            job = Fetch(key, self)
            self.jobs[key] = job
            job.done.connect(self.received)
            job.start()
        self.changed.emit()

    def received(self, key, rows, error, info=None):
        self.jobs.pop(key, None)
        self.snapshots[key] = (rows, error, time(), info or {})
        self.changed.emit()

    def tick(self):
        for key in SERVICES:
            if self.is_auto(key):
                rows, _, at, _ = self.snapshots.get(key, ([], "", 0, {}))
                expired = any(r[2] and r[2] <= time() for r in rows)
                if time() - at >= 300 or expired:
                    self.request(key)
            else:
                self.web[key] = browser.load(self.folder, key)
        interval = 2500 if browser.registered(self.folder) else 15000
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)
        self.changed.emit()

    def automatic(self, key):
        title = AUTO[key]
        if key in self.jobs and key not in self.snapshots:
            return Reading(title, None, "更新中…", "正在讀取方案限制")
        rows, error, at, info = self.snapshots.get(key, ([], "請重新整理。", 0, {}))
        if not rows:
            return Reading(title, None, "未取得", error or "資料已到期")
        return limits(title, rows, at, "本機" if key == "openai" else "CLI", info)

    def shutdown(self):
        self.timer.stop()
        for proc in self.findChildren(QProcess):
            if proc.state() != QProcess.NotRunning:
                proc.kill()
                proc.waitForFinished(1000)

    def read(self, key):
        if self.is_auto(key):
            return self.automatic(key)
        data = self.web.get(key)
        if not data:
            if self.prefer_local(key):
                return Reading("Codex", None, "連接 Codex", "雙擊 Astra，點選額度卡即可連接。")
            if browser.registered(self.folder):
                return Reading(SERVICES[key], None, "等待網頁", "請在 Chrome 打開用量限制面板。")
            return Reading(SERVICES[key], None, "連接 Chrome", "雙擊 Astra，點選額度卡即可設定。")
        title = browser.PRODUCTS[data["product"]]
        if time() - data["at"] >= WEB_TTL:
            return Reading(title, None, "待更新", "請重新整理 Chrome 用量頁面。")
        rows = [(browser.WINDOWS[r["kind"]], r["remaining"], r["reset"]) for r in data["rows"]]
        return limits(title, rows, data["at"], "Chrome", data)
