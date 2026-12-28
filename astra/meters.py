"""Shared quota controls for the journal and the right edge of the desktop."""

from PySide6.QtCore import QDateTime, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .common import ASSETS, FLOATING, MENU_STYLE, clamp, screen_rect
from .providers import AUTO
from .quota import SERVICES

FORM_STYLE = """
QDialog { background: #fbf9ff; }
QLabel, QCheckBox {color: #554465;}
QSpinBox, QDateTimeEdit, QComboBox {
  color: #39294a; background: white; border: 1px solid #d8cde6;
  padding: 7px; border-radius: 8px; min-height: 20px;
}
QPushButton {color: #5e4679; background: #ebe4f7; border: none;
             padding: 8px 14px; border-radius: 8px;}
QPushButton:hover {background: #e2d7f1;}
QPushButton#save {background: #765399; color: white;}
QPushButton#save:hover {background: #64468b;}
"""


class QuotaDialog(QDialog):
    def __init__(self, key, quotas, parent):
        super().__init__(parent)
        self.setWindowTitle("方案額度")
        self.setStyleSheet(FORM_STYLE)
        self.setFixedWidth(336)
        self.key, self.quotas = key, quotas
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 18, 20, 20)
        heading = QLabel(f"{SERVICES[key]}  ·  剩餘額度")
        heading.setStyleSheet("font-weight: bold; font-size: 18px;")
        layout.addWidget(heading)
        self.mode = QComboBox()
        self.mode.addItems([f"{SERVICES[key]} 對話方案（手動）", f"{AUTO[key]} 方案（自動）"])
        self.mode.setAccessibleName("額度來源")
        layout.addWidget(self.mode)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        value, _, reset = quotas.manual(key)
        self.value = QSpinBox()
        self.value.setRange(-1, 100)
        self.value.setSpecialValueText("尚未設定")
        self.value.setValue(value)
        self.value.setSuffix(" %")
        self.value.setAccessibleName("剩餘百分比")
        layout.addWidget(self.value)
        self.use_reset = QCheckBox("設定下次重設時間")
        self.reset = QDateTimeEdit()
        self.reset.setDisplayFormat("yyyy/MM/dd  HH:mm")
        self.reset.setCalendarPopup(True)
        now = QDateTime.currentDateTime()
        self.reset.setMinimumDateTime(now)
        pending = reset > now.toSecsSinceEpoch()
        self.reset.setDateTime(QDateTime.fromSecsSinceEpoch(reset) if pending else now.addSecs(18000))
        self.use_reset.setChecked(pending)
        self.reset.setEnabled(pending)
        self.use_reset.toggled.connect(self.reset.setEnabled)
        layout.addWidget(self.use_reset)
        layout.addWidget(self.reset)
        buttons = QHBoxLayout()
        self.clear = clear = QPushButton("清除")
        clear.clicked.connect(self.clear_record)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.submit = save = QPushButton("儲存")
        save.setObjectName("save")
        save.setDefault(True)
        save.clicked.connect(self.save)
        buttons.addWidget(clear)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        self.mode.setCurrentIndex(int(quotas.is_auto(key)))
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.change_mode()

    def change_mode(self):
        auto = self.mode.currentIndex() == 1
        for widget in (self.value, self.use_reset, self.reset, self.clear):
            widget.setVisible(not auto)
        self.submit.setText("同步額度" if auto else "儲存")
        if auto:
            tool = (
                "Codex CLI（以 ChatGPT 登入）"
                if self.key == "openai"
                else "Gemini CLI（Google 登入）及核心套件"
            )
            self.hint.setText(
                f"透過本機 {tool} 每 5 分鐘更新。圓環顯示最低剩餘比例。這與網頁版對話額度分開計算。"
            )
        else:
            self.hint.setText("依照方案頁面手動記錄剩餘百分比。到期後提示更新，不會自動扣除。")
        # The dialog is narrower than Qt's preferred width for long help text.
        self.ensurePolished()
        self.setFixedHeight(self.heightForWidth(self.width()))

    def clear_record(self):
        self.quotas.save_manual(self.key, -1)
        self.accept()

    def save(self):
        if self.mode.currentIndex() == 1:
            self.quotas.enable_auto(self.key)
            self.accept()
            return
        expiry = self.reset.dateTime().toSecsSinceEpoch() if self.use_reset.isChecked() else 0
        self.quotas.save_manual(self.key, self.value.value(), expiry)
        self.accept()


class QuotaHint(QWidget):
    """A rounded, click-through tooltip on a transparent top-level surface."""

    def __init__(self, parent):
        super().__init__(parent, FLOATING | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 11)
        layout.setSpacing(3)
        self.heading = QLabel()
        self.detail = QLabel()
        self.heading.setStyleSheet("color: white; font-size: 14px; font-weight: 600;")
        self.detail.setStyleSheet("color: #dfdfdf; font-size: 13px;")
        for label in (self.heading, self.detail):
            label.setTextFormat(Qt.PlainText)
            layout.addWidget(label)

    def set_reading(self, heading, detail):
        self.heading.setText(heading)
        self.detail.setText(detail)

    def text(self):
        return f"{self.heading.text()}\n{self.detail.text()}"

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#383838"))
        p.setPen(QPen(QColor("#555555"), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 13, 13)


class Meter(QAbstractButton):
    def __init__(self, key, quotas, compact=False):
        super().__init__()
        self.key, self.quotas, self.compact = key, quotas, compact
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46 if compact else 163, 46 if compact else 70)
        svg = (ASSETS / "icons" / f"{key}.svg").read_bytes()
        self.logo = QSvgRenderer(svg.replace(b"currentColor", b"#383838"), self)
        self.hint = QuotaHint(self)
        self.quotas.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.reading = self.quotas.read(self.key)
        item = self.reading
        amount = f"剩餘 {item.remaining}%" if item.remaining is not None else item.subtitle
        self.hint.set_reading(f"{item.title}　{amount}", item.detail)
        self.setAccessibleName(self.hint.text())
        if self.hint.isVisible():
            self.show_hint()
        self.update()

    def show_hint(self):
        self.hint.resize(self.hint.sizeHint())
        origin = self.mapToGlobal(QPoint())
        if self.compact:
            pos = origin + QPoint(-self.hint.width() - 15, (self.height() - self.hint.height()) // 2)
        else:
            pos = origin + QPoint(0, self.height() + 4)
        self.hint.move(clamp(pos, self.hint.size(), screen_rect(origin)))
        self.hint.show()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.show_hint()
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hint.hide()
        self.update()

    def hideEvent(self, event):
        self.hint.hide()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hover = self.underMouse() or self.hasFocus()
        if not self.compact:
            p.setPen(QPen(QColor("#b0b0b0" if hover else "#dedede"), 1))
            p.setBrush(QColor("#f5f5f5" if hover else "#fefefe"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 15, 15)
        cx, cy = (23, 23) if self.compact else (32, 35)
        ring = QRectF(cx - 18, cy - 18, 36, 36)
        p.setBrush(QColor("#f1f1f1" if hover else "#ffffff"))
        p.setPen(QPen(QColor("#d1d1d1" if hover else "#e2e2e2"), 2.75))
        p.drawEllipse(ring)
        value = self.reading.remaining
        if value is not None and value > 0:
            color = "#313131" if hover else "#626262"
            p.setPen(QPen(QColor(color), 2.75, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring, 90 * 16, -round(360 * 16 * value / 100))
        elif value is None:
            p.setPen(QPen(QColor("#929292"), 1.5, Qt.DotLine))
            p.drawEllipse(ring)
        self.logo.render(p, QRectF(cx - 10.5, cy - 10.5, 21, 21))
        if self.compact:
            return
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#333333"))
        p.drawText(62, 29, self.reading.title)
        font.setPixelSize(13)
        font.setWeight(QFont.Normal)
        p.setFont(font)
        p.setPen(QColor("#636363"))
        label = self.reading.subtitle
        if value is not None:
            label = ("最低剩餘 " if self.quotas.is_auto(self.key) else "剩餘 ") + f"{value}%"
        p.drawText(62, 51, label)


class Dock(QWidget):
    exit_requested = Signal()
    restored = Signal()
    notes = Signal()

    def __init__(self, quotas):
        super().__init__(None, FLOATING | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Astra")
        self.setFixedSize(60, 116)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 8, 7, 8)
        layout.setSpacing(8)
        self.meters = []
        for key in SERVICES:
            meter = Meter(key, quotas, True)
            meter.clicked.connect(self.restored)
            self.meters.append(meter)
            layout.addWidget(meter)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        capsule = QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
        radius = capsule.width() / 2
        p.setPen(QPen(QColor(0, 0, 0, 20), 3))
        p.drawRoundedRect(capsule.translated(0, 1), radius, radius)
        p.setPen(QPen(QColor("#c9c9c9"), 1))
        p.setBrush(QColor("#fafafa"))
        p.drawRoundedRect(capsule, radius, radius)
        p.setPen(QPen(QColor("#dedede"), 1))
        p.drawLine(19, self.height() // 2, self.width() - 19, self.height() // 2)

    def at_edge(self, anchor):
        screen = screen_rect(anchor)
        pos = QPoint(screen.right() - self.width(), anchor.y() - self.height() // 2)
        self.move(clamp(pos, self.size(), screen))
        self.show()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(MENU_STYLE)
        menu.addAction("展開 Astra", self.restored.emit)
        menu.addAction("打開記事本", self.notes.emit)
        menu.addSeparator()
        menu.addAction("結束 Astra", self.exit_requested.emit)
        menu.exec(event.globalPos())
        menu.deleteLater()
