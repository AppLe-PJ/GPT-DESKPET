"""Shared quota controls for the journal and the right edge of the desktop."""

from PySide6.QtCore import QDateTime, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QCheckBox, QDateTimeEdit, QDialog, QHBoxLayout,
    QLabel, QMenu, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from .common import ASSETS, FLOATING, MENU_STYLE, clamp, screen_rect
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
        self.hint = QLabel("依照方案頁面手動記錄，Astra 不會自動扣除用量。到期後會提示更新。")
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
        clear = QPushButton("清除")
        clear.clicked.connect(self.clear_record)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("儲存")
        save.setObjectName("save")
        save.setDefault(True)
        save.clicked.connect(self.save)
        buttons.addWidget(clear)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def clear_record(self):
        self.quotas.save_manual(self.key, -1)
        self.accept()

    def save(self):
        expiry = self.reset.dateTime().toSecsSinceEpoch() if self.use_reset.isChecked() else 0
        self.quotas.save_manual(self.key, self.value.value(), expiry)
        self.accept()


class Meter(QAbstractButton):
    def __init__(self, key, quotas, compact=False):
        super().__init__()
        self.key, self.quotas, self.compact = key, quotas, compact
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46 if compact else 163, 46 if compact else 70)
        svg = (ASSETS / "icons" / f"{key}.svg").read_bytes()
        self.logo = QSvgRenderer(svg.replace(b"currentColor", b"#28202f"), self)
        self.hint = QLabel(self, FLOATING | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.hint.setAttribute(Qt.WA_ShowWithoutActivating)
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setStyleSheet("background:#413452;color:#fffaff;padding:9px 13px;font-size:13px;")
        self.quotas.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.reading = self.quotas.read(self.key)
        item = self.reading
        amount = f"剩餘 {item.remaining}%" if item.remaining is not None else item.subtitle
        text = f"{item.title}　{amount}\n{item.detail}"
        self.setAccessibleName(text)
        self.hint.setText(text)
        if self.hint.isVisible():
            self.show_hint()
        self.update()

    def show_hint(self):
        self.hint.adjustSize()
        origin = self.mapToGlobal(QPoint())
        if self.compact:
            pos = origin + QPoint(-self.hint.width() - 7, (self.height() - self.hint.height()) // 2)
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
            p.setPen(QPen(QColor("#bba4db" if hover else "#e5ddef"), 1))
            p.setBrush(QColor("#f7f2ff" if hover else "#fefcff"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 15, 15)
        cx, cy = (23, 23) if self.compact else (32, 35)
        ring = QRectF(cx - 19, cy - 19, 38, 38)
        p.setBrush(QColor("#fffbf6" if self.compact else "white"))
        p.setPen(QPen(QColor("#d5c8e5" if hover else "#e5deeb"), 3))
        p.drawEllipse(ring)
        value = self.reading.remaining
        if value is not None and value > 0:
            color = "#a26acf" if self.key == "openai" else "#638adc"
            p.setPen(QPen(QColor("#e5896e" if value <= 15 else color), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring, 90 * 16, -round(360 * 16 * value / 100))
        elif value is None:
            p.setPen(QPen(QColor("#988fa1"), 1.5, Qt.DotLine))
            p.drawEllipse(ring)
        self.logo.render(p, QRectF(cx - 10.5, cy - 10.5, 21, 21))
        if self.compact:
            return
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#392d49"))
        p.drawText(62, 29, self.reading.title)
        font.setPixelSize(13)
        font.setWeight(QFont.Normal)
        p.setFont(font)
        p.setPen(QColor("#736282"))
        label = self.reading.subtitle if value is None else f"剩餘 {value}%"
        p.drawText(62, 51, label)


class Dock(QWidget):
    exit_requested = Signal()
    restored = Signal()
    notes = Signal()

    def __init__(self, quotas):
        super().__init__(None, FLOATING | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Astra")
        self.setFixedSize(46, 98)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.meters = []
        for key in SERVICES:
            meter = Meter(key, quotas, True)
            meter.clicked.connect(self.restored)
            self.meters.append(meter)
            layout.addWidget(meter)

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
