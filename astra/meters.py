"""Shared quota controls for the journal and the right edge of the desktop."""

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import browser
from .appearance import SourcePicker
from .common import ASSETS, FLOATING, MENU_STYLE, WindowDrag, clamp, screen_rect
from .providers import AUTO
from .quota import SERVICES, percent, stamp

FORM_STYLE = """
QDialog { background: #fafafa; }
QLabel {color: #505050;}
QComboBox {
  color: #333; background: white; border: 1px solid #d9d9d9;
  padding: 7px; border-radius: 8px; min-height: 20px;
}
QComboBox::drop-down {border: 0; width: 28px;}
QComboBox::down-arrow {image: none;}
QComboBox QAbstractItemView {
  color: #303030; background: white;
  selection-background-color: #e5e5e5; selection-color: #222222;
}
QPushButton {color: #424242; background: #eaeaea; border: none;
             padding: 8px 12px; border-radius: 8px;}
QPushButton:hover {background: #dfdfdf;}
QPushButton#save {background: #383838; color: white;}
QPushButton#save:hover {background: #565656;}
"""


class QuotaDialog(QDialog):
    def __init__(self, key, quotas, parent):
        super().__init__(parent)
        self.setWindowTitle("方案額度")
        self.setStyleSheet(FORM_STYLE)
        self.setFixedWidth(364)
        self.key, self.quotas = key, quotas
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 18, 20, 20)
        heading = QLabel("額度來源")
        heading.setStyleSheet("font-weight: bold; font-size: 18px;")
        layout.addWidget(heading)
        self.mode = SourcePicker()
        self.mode.addItems([f"{SERVICES[key]} 網頁 · Chrome", f"{AUTO[key]} · 本機同步"])
        if key == "openai":
            self.mode.addItem("Codex 網頁 · Chrome")
        self.mode.setAccessibleName("額度來源")
        layout.addWidget(self.mode)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.copy = QPushButton("複製擴充功能資料夾路徑")
        self.copy.clicked.connect(self.copy_path)
        layout.addWidget(self.copy)
        buttons = QHBoxLayout()
        self.disable = QPushButton("中斷連接")
        self.disable.clicked.connect(self.disconnect_source)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.submit = QPushButton()
        self.submit.setObjectName("save")
        self.submit.setDefault(True)
        self.submit.clicked.connect(self.save)
        buttons.addWidget(self.disable)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.submit)
        layout.addLayout(buttons)
        web_mode = 2 if quotas.web_product(key) == "codex" else 0
        self.mode.setCurrentIndex(1 if quotas.prefer_local(key) else web_mode)
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.change_mode()

    def change_mode(self):
        local = self.mode.currentIndex() == 1
        installed = browser.registered(self.quotas.folder)
        self.copy.setVisible(not local and installed)
        self.disable.setVisible(self.quotas.is_auto(self.key) if local else installed)
        if local:
            self.submit.setText("同步額度")
            if self.key == "openai":
                self.hint.setText(
                    "用已登入的 Codex 接收額度通知，每分鐘核對一次，閒置時每 5 分鐘核對。"
                    "指向圓環可查看各項上限、點數和重置券。若找不到工具，請安裝 Codex CLI 並登入。"
                )
            else:
                self.hint.setText(
                    "使用 Gemini CLI 與核心套件，每 5 分鐘更新各模型限制。"
                    "若要看 Gemini 網頁的目前用量和每週上限，請選 Chrome。"
                )
        elif installed:
            self.submit.setText("套用")
            self.hint.setText(
                "1. 在 Chrome 開啟 chrome://extensions，打開「開發人員模式」。\n"
                "2. 按「載入未封裝項目」，貼上下方按鈕複製的資料夾路徑。\n"
                "3. 重新整理用量頁並展開額度面板。之後頁面顯示新數值時會自動同步。"
            )
        else:
            self.submit.setText("連接 Chrome")
            self.hint.setText(
                "先為這個 Windows 使用者登記本機連線，再依提示載入 Chrome 擴充功能。"
                "只同步網頁顯示的額度、方案和重設時間。"
            )
        self.ensurePolished()
        self.setFixedHeight(self.heightForWidth(self.width()))

    def copy_path(self):
        QApplication.clipboard().setText(str(self.quotas.folder / "Chrome"))
        self.copy.setText("已複製路徑")

    def disconnect_source(self):
        if self.mode.currentIndex() == 1:
            self.quotas.use_browser(self.key)
        else:
            if (
                QMessageBox.question(
                    self,
                    "中斷 Chrome 連接",
                    "確定中斷兩個網站的本機連線並清除網頁額度快取嗎？"
                    "如需移除擴充功能，請另至 Chrome 管理。",
                )
                != QMessageBox.Yes
            ):
                return
            try:
                browser.uninstall(self.quotas.folder)
            except OSError:
                QMessageBox.warning(self, "Chrome", "無法移除本機連線，請稍後重試。")
                return
            self.quotas.tick()
        self.accept()

    def save(self):
        if self.mode.currentIndex() == 1:
            self.quotas.enable_auto(self.key)
        else:
            if not browser.registered(self.quotas.folder):
                try:
                    browser.install(self.quotas.folder)
                except OSError:
                    QMessageBox.warning(self, "Chrome", "無法登記連線。請完整解壓縮 Windows 版後重試。")
                    return
                self.change_mode()
                return
            product = "codex" if self.mode.currentIndex() == 2 else "chatgpt"
            self.quotas.use_browser(self.key, product)
        self.accept()


class QuotaHint(QWidget):
    """Monochrome popover with matching rows for Codex and Gemini."""

    def __init__(self, parent):
        super().__init__(parent, FLOATING | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.normal = QFont(self.font())
        self.normal.setPixelSize(15)
        self.bold = QFont(self.normal)
        self.bold.setWeight(QFont.Bold)
        self.small = QFont(self.font())
        self.small.setPixelSize(13)

    def set_reading(self, item):
        self.heading = item.title + (f"  ·  {item.plan} 方案" if item.plan else "")
        self.detail = item.detail
        self.lines = [
            (label, f"剩餘 {percent(value)}", f"重設時間　{stamp(reset)}" if reset else "")
            for label, value, reset in item.rows[:8]
        ]
        if item.points:
            self.lines.append(("點數", f"{item.points} 點數", ""))
        if item.resets is not None:
            sub = f"最近到期　{stamp(item.expires)}" if item.expires else ""
            self.lines.append(("重置券", f"{item.resets} 張", sub))
        if not self.lines:
            self.heading += "　" + item.label
        self.update()

    def text(self):
        return "\n".join([self.heading, *["　".join(line) for line in self.lines], self.detail])

    def sizeHint(self):
        metrics = QFontMetrics(self.bold)
        width = max(
            metrics.horizontalAdvance(self.heading),
            QFontMetrics(self.small).horizontalAdvance(self.detail),
        )
        height = 68
        for name, value, sub in self.lines:
            width = max(width, metrics.horizontalAdvance(name + value) + 32)
            if sub:
                width = max(width, QFontMetrics(self.small).horizontalAdvance(sub))
            height += 29 + (19 if sub else 0)
        return QSize(max(234, width + 36), height)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#d2d2d2"), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 15, 15)
        p.setFont(self.bold)
        p.setPen(QColor("#323232"))
        p.drawText(17, 25, self.heading)
        right = self.width() - 17
        p.setPen(QColor("#e4e4e4"))
        p.drawLine(17, 36, right, 36)
        y = 59
        for name, value, sub in self.lines:
            p.setPen(QColor("#303030"))
            p.setFont(self.normal)
            p.drawText(17, y, name)
            p.setFont(self.bold)
            p.drawText(right - p.fontMetrics().horizontalAdvance(value), y, value)
            if sub:
                y += 19
                p.setFont(self.small)
                p.setPen(QColor("#6a6a6a"))
                p.drawText(17, y, sub)
            y += 29
        p.setFont(self.small)
        p.setPen(QColor("#747474"))
        p.drawText(17, self.height() - 12, self.detail)


class Meter(QAbstractButton):
    def __init__(self, key, quotas, compact=False):
        super().__init__()
        self.key, self.quotas, self.compact = key, quotas, compact
        self.setCursor(Qt.PointingHandCursor)
        if compact:
            # Each half remains a full-height click target around the smaller icon.
            self.setFixedSize(40, 58)
        else:
            self.setFixedSize(163, 70)
        svg = (ASSETS / "icons" / f"{key}.svg").read_bytes()
        self.logo = QSvgRenderer(svg.replace(b"currentColor", b"#383838"), self)
        self.hint = QuotaHint(self)
        self.quotas.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.reading = self.quotas.read(self.key)
        self.hint.set_reading(self.reading)
        self.setAccessibleName(self.hint.text())
        if self.hint.isVisible():
            self.show_hint()
        self.update()

    def show_hint(self):
        self.hint.resize(self.hint.sizeHint())
        origin = self.mapToGlobal(QPoint())
        area = screen_rect(origin)
        if self.compact:
            dx = -self.hint.width() - 15
            if origin.x() + dx < area.left():
                dx = self.width() + 15
            pos = origin + QPoint(dx, (self.height() - self.hint.height()) // 2)
        else:
            pos = origin + QPoint(0, self.height() + 4)
        self.hint.move(clamp(pos, self.hint.size(), area))
        self.hint.show()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.quotas.viewed(self.key)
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
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        hover = self.underMouse() or self.hasFocus()
        if not self.compact:
            p.setPen(QPen(QColor("#b0b0b0" if hover else "#dedede"), 1))
            p.setBrush(QColor("#f5f5f5" if hover else "#fefefe"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 15, 15)
        cx, cy = (self.width() / 2, self.height() / 2) if self.compact else (32, 35)
        radius, stroke, icon = (14, 2.25, 17) if self.compact else (18, 2.75, 21)
        ring = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        p.setBrush(QColor("#f1f1f1" if hover else "#ffffff"))
        p.setPen(QPen(QColor("#d1d1d1" if hover else "#e2e2e2"), stroke))
        p.drawEllipse(ring)
        value = self.reading.remaining
        if value is not None and value > 0:
            color = "#313131" if hover else "#626262"
            style = Qt.DashLine if self.reading.stale else Qt.SolidLine
            p.setPen(QPen(QColor(color), stroke, style, Qt.RoundCap))
            p.drawArc(ring, 90 * 16, -round(360 * 16 * value / 100))
        elif value is None:
            p.setPen(QPen(QColor("#929292"), 1.5, Qt.DotLine))
            p.drawEllipse(ring)
        self.logo.render(p, QRectF(cx - icon / 2, cy - icon / 2, icon, icon))
        if self.compact:
            return
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setWeight(QFont.Bold)
        p.setFont(font)
        p.setPen(QColor("#333333"))
        p.drawText(62, 29, self.reading.title)
        font.setPixelSize(13)
        font.setWeight(QFont.Medium)
        p.setFont(font)
        p.setPen(QColor("#636363"))
        if p.fontMetrics().horizontalAdvance(self.reading.label) > self.width() - 68:
            font.setPixelSize(11)
            p.setFont(font)
        p.drawText(62, 51, self.reading.label)


class Dock(QWidget):
    exit_requested = Signal()
    restored = Signal()
    notes = Signal()

    def __init__(self, quotas):
        super().__init__(None, FLOATING | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Astra")
        self.setFixedSize(44, 124)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(0)
        self.meters = []
        self.drag = None
        self.moved = False
        self.installEventFilter(self)
        for key in SERVICES:
            meter = Meter(key, quotas, True)
            meter.clicked.connect(self.restored)
            meter.installEventFilter(self)
            self.meters.append(meter)
            layout.addWidget(meter)
        self.menu = QMenu(self)
        self.menu.setStyleSheet(MENU_STYLE)
        self.menu.addAction("展開 Astra", self.restored.emit)
        self.menu.addAction("打開記事本", self.notes.emit)
        self.menu.addSeparator()
        self.menu.addAction("結束 Astra", self.exit_requested.emit)

    def eventFilter(self, widget, event):
        # The buttons cover nearly the entire capsule. Retain their normal click
        # handling until a drag crosses the system's movement threshold.
        kind = event.type()
        if (
            kind in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick)
            and event.button() == Qt.LeftButton
        ):
            self.drag = WindowDrag(self, event.globalPosition().toPoint())
        elif self.drag is not None:
            if kind == QEvent.Enter and self.drag.moved:
                return True
            if kind == QEvent.MouseMove and self.drag.update(self, event.globalPosition().toPoint()):
                self.moved = True
                for meter in self.meters:
                    meter.setDown(False)
                    meter.hint.hide()
                return True
            if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                moved = self.drag.moved
                self.drag = None
                if moved:
                    return True
        return False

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
        center = self.width() // 2
        p.drawLine(center - 8, self.height() // 2, center + 8, self.height() // 2)

    def at_edge(self, anchor):
        self.moved = False
        self.drag = None
        self.fit_screen(anchor)
        self.show()

    def fit_screen(self, anchor):
        if self.moved:
            self.move(clamp(self.pos(), self.size(), screen_rect(self.geometry().center())))
            return
        screen = screen_rect(anchor)
        y = screen.top() + (screen.height() - self.height()) // 2
        pos = QPoint(screen.right() - self.width(), y)
        self.move(clamp(pos, self.size(), screen))

    def contextMenuEvent(self, event):
        self.menu.exec(event.globalPos())
