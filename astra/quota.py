"""Plan limits only. No data and an exhausted plan must never look the same."""

from dataclasses import dataclass
from datetime import datetime
from time import time

from PySide6.QtCore import QObject, QTimer, Signal

from .providers import AUTO, Fetch

SERVICES = {"openai": "ChatGPT", "gemini": "Gemini"}


def stamp(epoch):
    return datetime.fromtimestamp(epoch).strftime("%m/%d %H:%M")


@dataclass(frozen=True)
class Reading:
    title: str
    remaining: int | None
    subtitle: str
    detail: str


class Quotas(QObject):
    changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.jobs = {}
        self.snapshots = {}
        self.timer = QTimer(self, interval=15000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.tick()

    def is_auto(self, key):
        return self.settings.value(f"auto/{key}", False, type=bool)

    def enable_auto(self, key):
        self.settings.setValue(f"auto/{key}", True)
        self.settings.sync()
        self.request(key)

    def request(self, key):
        if key not in self.jobs:
            job = Fetch(key, self)
            self.jobs[key] = job
            job.done.connect(self.received)
            job.start()
        self.changed.emit()

    def received(self, key, rows, error):
        self.jobs.pop(key, None)
        self.snapshots[key] = (rows, error, time())
        self.changed.emit()

    def tick(self):
        for key in SERVICES:
            if self.is_auto(key):
                rows, _, at = self.snapshots.get(key, ([], "", 0))
                expired = any(r[2] and r[2] <= time() for r in rows)
                if time() - at >= 300 or expired:
                    self.request(key)
        self.changed.emit()

    def automatic(self, key):
        title = AUTO[key]
        if key in self.jobs:
            return Reading(title, None, "更新中…", "正在讀取方案限制")
        rows, error, at = self.snapshots.get(key, ([], "請重新整理。", 0))
        rows = sorted((row for row in rows if not row[2] or row[2] > time()), key=lambda r: r[1])
        if not rows:
            return Reading(title, None, "未取得", error or "資料已到期")
        details = [f"各項限制 · {stamp(at)} 更新"]
        for name, pct, reset in rows[:8]:
            info = f"{name}　{pct}%"
            if reset:
                info += f"　{stamp(reset)} 重設"
            details.append(info)
        return Reading(title, rows[0][1], "最低剩餘", "\n".join(details))

    def shutdown(self):
        self.timer.stop()
        for job in self.findChildren(Fetch):
            if job.process.state() != job.process.ProcessState.NotRunning:
                job.process.kill()
                job.process.waitForFinished(1000)

    def manual(self, key):
        prefix = f"manual/{key}/"
        return tuple(
            self.settings.value(prefix + field, default, type=int)
            for field, default in (("remaining", -1), ("updated", 0), ("reset", 0))
        )

    def save_manual(self, key, remaining, reset=0):
        if not -1 <= remaining <= 100:
            raise ValueError("Invalid remaining percentage")
        prefix = f"manual/{key}/"
        self.settings.setValue(f"auto/{key}", False)
        self.settings.setValue(prefix + "remaining", remaining)
        self.settings.setValue(prefix + "updated", int(time()))
        self.settings.setValue(prefix + "reset", reset)
        self.settings.sync()
        self.changed.emit()

    def read(self, key):
        if self.is_auto(key):
            return self.automatic(key)
        title = SERVICES[key]
        value, updated, reset = self.manual(key)
        if not 0 <= value <= 100:
            return Reading(title, None, "設定額度", "尚未設定方案額度")
        if reset and reset <= time():
            return Reading(title, None, "待更新", "上次記錄已到期，請更新")
        detail = f"手動記錄於 {stamp(updated)}"
        if reset:
            detail += f"\n重設時間　{stamp(reset)}"
        return Reading(title, value, "手動", detail)
