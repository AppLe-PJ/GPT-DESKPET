"""Plan limits only. No data and an exhausted plan must never look the same."""

from dataclasses import dataclass
from datetime import datetime
from time import time

from PySide6.QtCore import QObject, QTimer, Signal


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
        self.timer = QTimer(self, interval=15000)
        self.timer.timeout.connect(self.changed)
        self.timer.start()

    def manual(self, key):
        prefix = f"manual/{key}/"
        return tuple(self.settings.value(prefix + field, default, type=int)
                     for field, default in (("remaining", -1), ("updated", 0), ("reset", 0)))

    def save_manual(self, key, remaining, reset=0):
        if not -1 <= remaining <= 100:
            raise ValueError("Invalid remaining percentage")
        prefix = f"manual/{key}/"
        self.settings.setValue(prefix + "remaining", remaining)
        self.settings.setValue(prefix + "updated", int(time()))
        self.settings.setValue(prefix + "reset", reset)
        self.settings.sync()
        self.changed.emit()

    def read(self, key):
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
