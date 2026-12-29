"""The notebook's session-only opt-in and preview for Codex work reactions."""

from datetime import datetime
from functools import partial
from pathlib import Path
from time import time

from PySide6.QtCore import Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .meters import FORM_STYLE
from .observer import ProjectFeed
from .work import Status

TASK = {
    "waiting": "等待新任務",
    "working": "任務中",
    "done": "本輪結束",
    "error": "任務出錯",
    "stopped": "已中斷",
    "quiet": "暫無新狀態",
    "missing": "找不到本機紀錄",
    "unavailable": "讀取中斷，重試中",
}
TEST = {"running": "測試中", "failed": "測試失敗", "passed": "測試通過", "unknown": "結果未知"}
LINES = {
    "working": ("curious", "開工啦，我幫你看著。"),
    "running": ("shy", "測試中……尾巴先收好。"),
    "failed": ("nervous", "這次測試沒過，先別急。"),
    "passed": ("happy", "這次測試過了。星星給你！"),
    "done": ("happy", "這一輪結束了，伸個懶腰吧。"),
    "stopped": ("resigned", "先停在這裡吧。"),
    "error": ("surprised", "咦？這次任務出了點狀況。"),
    "unknown": ("curious", "還沒確認測試結果喔。"),
}
DEMO = (
    Status("working"),
    Status("working", "running"),
    Status("working", "failed"),
    Status("working", "running"),
    Status("working", "passed"),
    Status("done", "passed"),
)


def description(status):
    title = TASK[status.task]
    return f"{title} · {TEST[status.test]}" if status.test else title


class WorkRow(QFrame):
    reaction = Signal(object)
    result = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.setObjectName("work")
        self.setStyleSheet("""
            #work {background: #efefef; border-radius: 12px;}
            #project {color: #333; font-weight: bold;}
            #activity {color: #555; font-size: 13px;}
            QPushButton {background: #fefefe; border: 1px solid #dcdcdc;
                         font-size: 13px; padding: 4px 9px; border-radius: 8px;}
            QPushButton:hover, QPushButton:focus {background: #e3e3e3;}
        """)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 7, 6)
        row.setSpacing(6)
        self.name = QLabel()
        self.name.setObjectName("project")
        self.name.setTextFormat(Qt.PlainText)
        self.activity = QLabel()
        self.activity.setObjectName("activity")
        self.action = QPushButton()
        self.action.setCursor(Qt.PointingHandCursor)
        self.action.clicked.connect(self.configure)
        row.addWidget(self.name)
        row.addStretch()
        row.addWidget(self.activity)
        row.addWidget(self.action)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.tick)
        self.result.connect(self.received)
        self.stop()

    def stop(self):
        self.timer.stop()
        self.feed = self.project = self.demo = None
        self.status = Status()
        self.name.setText("Codex 工作")
        self.name.setToolTip("")
        self.activity.setText("試用")
        self.activity.setToolTip("")
        self.action.setText("選擇專案")
        self.reaction.emit(None)

    def observe(self, project):
        self.stop()
        self.project = project
        self.feed = ProjectFeed(project)
        self.name.setText(
            self.name.fontMetrics().elidedText(project.name or str(project), Qt.ElideMiddle, 106)
        )
        self.name.setToolTip(str(project))
        self.action.setText("管理")
        self.activity.setText(description(self.status))
        self.tick()

    def preview(self):
        self.stop()
        self.name.setText("試播")
        self.action.setText("停止")
        self.demo = iter(DEMO)
        self.tick()

    def tick(self):
        if self.demo is not None:
            status = next(self.demo, None)
            if status is None:
                self.stop()
            else:
                self.present(status)
                self.timer.start(3500)
        elif self.feed is not None:
            QThreadPool.globalInstance().start(partial(self.poll, self.feed))

    def poll(self, feed):
        # One bounded read at a time, never on the UI thread.
        status = feed.poll()
        self.result.emit(feed, status)

    @Slot(object, object)
    def received(self, feed, status):
        if self.feed is not feed:  # Stopped or changed projects during I/O.
            return
        if self.status != status:
            self.present(status)
        self.timer.start(1500)

    def present(self, status):
        previous = self.status
        self.status = status
        self.activity.setText(description(status))
        stamp = datetime.fromtimestamp(status.at).strftime("%H:%M:%S") if status.at else ""
        self.activity.setToolTip(f"最近事件 {stamp}" if stamp else "")
        if self.demo is None and not 0 <= time() - status.at < 45:
            return
        key = status.task
        if key == "working" and status.test:
            key = status.test
        if key == "done" and status.test:
            # Keep the last test reaction (even if still queued) when a turn ends.
            if previous.test == status.test:
                return
            key = status.test
        if key in LINES and (previous.task, previous.test) != (status.task, status.test):
            self.reaction.emit(LINES[key])

    def configure(self):
        if self.demo is not None:
            self.stop()
            return
        dialog = WorkDialog(self)
        dialog.exec()
        dialog.deleteLater()


class WorkDialog(QDialog):
    def __init__(self, row):
        super().__init__(row)
        self.setWindowTitle("Astra · Codex 工作")
        self.setStyleSheet(FORM_STYLE)
        self.setFixedWidth(372)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(12)
        heading = QLabel("觀察 Codex 工作")
        heading.setStyleSheet("font-weight: bold; font-size: 18px; color: #303030;")
        layout.addWidget(heading)
        if row.project:
            path = QLabel()
            path.setTextFormat(Qt.PlainText)
            path.setText(path.fontMetrics().elidedText(str(row.project), Qt.ElideMiddle, 325))
            path.setToolTip(str(row.project))
            layout.addWidget(path)
        self.hint = QLabel(
            "請選擇 Codex 開啟的專案資料夾。Astra 會比對本機工作紀錄的檔頭，只從相符專案的新事件辨識任務狀態、測試指令與結束碼。\n\n"
            "紀錄中也有對話。Astra 不會保存或上傳內容，也不會更改專案。結束 Astra 後會停止觀察。"
        )
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        buttons = QHBoxLayout()
        alternate = QPushButton("停止觀察" if row.project else "試播反應")
        alternate.clicked.connect(row.stop if row.project else row.preview)
        alternate.clicked.connect(self.accept)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        select = QPushButton("更換專案" if row.project else "選擇專案")
        select.setObjectName("save")
        select.setDefault(True)
        select.clicked.connect(self.choose)
        buttons.addWidget(alternate)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(select)
        layout.addLayout(buttons)
        self.ensurePolished()
        self.setFixedHeight(self.heightForWidth(self.width()))

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, "選擇 Codex 的專案資料夾")
        if path:
            self.parent().observe(Path(path))
            self.accept()
