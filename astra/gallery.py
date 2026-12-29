"""Browse Astra's existing expressions and lines without changing the active project."""

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .appearance import draw_chevron, sprite
from .behavior import MOODS, preview_lines

STYLE = """
#stage {background: white; border: 1px solid #dedede; border-radius: 15px;}
#mood {font-size: 17px;}
#index {color: #737373; font-size: 13px;}
#dialogue {color: #333; font-size: 15px;}
#divider {background: #eaeaea;}
#play {color: #fff; background: #404040; border-radius: 9px; padding: 5px 10px;}
#play:hover, #play:focus {background: #606060;}
#play:disabled {background: #eeeeee; color: #696969;}
QToolButton {color: #484848; font-size: 13px; background: white; border-radius: 12px;
             border: 1px solid #e1e1e1; padding: 0;}
QToolButton:hover, QToolButton:focus {background: #eee; border-color: #aaa;}
QToolButton:checked {background: #eaeaea; border: 2px solid #555; color: #222;}
#portrait {background: transparent; border: none;}
"""


class LineArrow(QAbstractButton):
    def __init__(self, step):
        super().__init__()
        self.step = step
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("上一句" if step < 0 else "下一句")
        self.setToolTip(self.accessibleName())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#dfdfdf" if self.underMouse() or self.hasFocus() else "#f3f3f3"))
        p.drawEllipse(QRectF(self.rect()))
        p.translate(QRectF(self.rect()).center())
        p.scale(self.step, 1)
        p.setPen(QPen(QColor("#505050"), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        draw_chevron(p, 4)


class Gallery(QWidget):
    play = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        stage = QFrame()
        stage.setObjectName("stage")
        layout.addWidget(stage, 1)
        panel = QGridLayout(stage)
        panel.setContentsMargins(12, 8, 12, 9)
        panel.setSpacing(6)
        panel.setColumnStretch(0, 1)
        panel.setColumnStretch(2, 1)

        self.title = QLabel()
        self.title.setObjectName("mood")
        self.index = QLabel()
        self.index.setObjectName("index")
        caption = QVBoxLayout()
        caption.setContentsMargins(4, 4, 0, 0)
        caption.setSpacing(2)
        caption.addWidget(self.title)
        caption.addWidget(self.index)
        caption.addStretch()
        panel.addLayout(caption, 0, 0)

        self.portrait = QToolButton()
        self.portrait.setObjectName("portrait")
        self.portrait.setIconSize(QSize(120, 120))
        self.portrait.setFixedSize(120, 120)
        self.portrait.setCursor(Qt.PointingHandCursor)
        self.portrait.clicked.connect(self.audition)
        panel.addWidget(self.portrait, 0, 1, Qt.AlignCenter)

        self.try_button = QPushButton("試播")
        self.try_button.setObjectName("play")
        self.try_button.setCursor(Qt.PointingHandCursor)
        self.try_button.clicked.connect(self.audition)
        panel.addWidget(self.try_button, 0, 2, Qt.AlignTop | Qt.AlignRight)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        panel.addWidget(divider, 1, 0, 1, 3)
        dialogue = QHBoxLayout()
        dialogue.setSpacing(4)
        self.line = QLabel()
        self.line.setObjectName("dialogue")
        self.line.setAlignment(Qt.AlignCenter)
        self.line.setFixedHeight(28)
        self.previous = LineArrow(-1)
        self.next = LineArrow(1)
        self.previous.clicked.connect(lambda: self.change_line(-1))
        self.next.clicked.connect(lambda: self.change_line(1))
        dialogue.addWidget(self.previous)
        dialogue.addWidget(self.line, 1)
        dialogue.addWidget(self.next)
        panel.addLayout(dialogue, 2, 0, 1, 3)

        grid = QGridLayout()
        grid.setSpacing(6)
        layout.addLayout(grid)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for i, (key, label) in enumerate(MOODS.items()):
            button = QToolButton()
            button.setText(label)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setIcon(QIcon(sprite(key)))
            button.setIconSize(QSize(44, 44))
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setFixedHeight(69)
            button.clicked.connect(lambda checked=False, mood=key: self.select(mood))
            self.buttons[key] = button
            self.group.addButton(button)
            grid.addWidget(button, i // 5, i % 5)
        self.select("happy")
        self.set_quiet(False)

    def set_quiet(self, quiet):
        self.try_button.setEnabled(not quiet)
        self.try_button.setText("靜音" if quiet else "試播")
        tip = "半身模式保持安靜，切回全身即可試播" if quiet else "在桌面上的 Astra 試播目前表情與台詞"
        self.try_button.setToolTip(tip)
        self.portrait.setToolTip(tip)
        self.portrait.setCursor(Qt.ArrowCursor if quiet else Qt.PointingHandCursor)

    def select(self, mood):
        self.mood = mood
        button = self.buttons[mood]
        button.setChecked(True)
        self.title.setText(MOODS[mood])
        self.portrait.setIcon(button.icon())
        self.portrait.setAccessibleName(f"試播{MOODS[mood]}表情")
        self.lines = preview_lines(mood)
        self.position = 0
        for button in (self.previous, self.next):
            button.setVisible(len(self.lines) > 1)
        self.change_line(0)

    def change_line(self, step):
        if not self.lines:
            self.index.clear()
            self.line.setText("待機時，Astra 會靜靜陪著你。")
            return
        self.position = (self.position + step) % len(self.lines)
        self.index.setText(f"{self.position + 1} / {len(self.lines)}")
        self.line.setText(self.lines[self.position])

    def audition(self):
        if not self.try_button.isEnabled():
            return
        self.play.emit(self.mood, self.lines[self.position] if self.lines else "")
        # Some window managers activate the speech bubble despite its no-focus flags.
        self.window().activateWindow()
