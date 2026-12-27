from pathlib import Path

from PySide6.QtCore import QIODevice, QPoint, QRectF, QSaveFile, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .common import FLOATING, clamp, screen_rect
from .meters import Meter, QuotaDialog
from .quota import SERVICES

STYLE = """
QLabel {color:#6e5c81; background: transparent;}
#name {font: bold 25px Georgia, serif; color:#442e60;}
#stars {font-size: 24px; color:#9269c8;}
#subtitle {font-size:14px; font-weight:600; color:#78589a}
#status, #count {font-size:12px; color:#786a85;}
QPlainTextEdit {color:#40334f; background:#fffefd; border:1px solid #e9e1ef;
                border-radius:15px; padding:9px; font-size:15px; selection-background-color:#916dc4;}
QPlainTextEdit:focus {border:1px solid #d5c2ee;}
QPushButton {border:none; padding:4px 6px; border-radius:8px; color:#644981;
             background: transparent; font-size:13px;}
QPushButton:hover, QPushButton:focus {background:#e8dcf7;}
QPushButton#close {font-size:21px; padding:0;}
QPushButton#fold {background: #e8def5; color:#634388;}
QPushButton#fold:hover {background: #ddd0f2;}
QScrollBar:vertical {width:6px; margin:8px 0; background:transparent;}
QScrollBar::handle:vertical {min-height:20px; background:#dfd2ef; border-radius:3px;}
QScrollBar::add-line, QScrollBar::sub-line {height:0;}
"""


class Notebook(QWidget):
    fold = Signal()

    def __init__(self, path: Path, quotas):
        super().__init__(None, FLOATING)
        self.path, self.quotas = path, quotas
        self.offset = None
        self.setWindowTitle("Astra · 隨手記")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedSize(388, 426)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 23, 26, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.setSpacing(7)
        for name, text in (("stars", "✦"), ("name", "Astra"), ("subtitle", "隨手記")):
            label = QLabel(text)
            label.setObjectName(name)
            header.addWidget(label)
        header.addStretch()
        fold = QPushButton("收起  ›")
        fold.setObjectName("fold")
        fold.setFixedSize(62, 28)
        fold.setToolTip("縮到螢幕右側")
        fold.clicked.connect(self.fold)
        header.addWidget(fold)
        close = QPushButton("×")
        close.setObjectName("close")
        close.setFixedSize(28, 28)
        close.setToolTip("關閉記事本  Esc")
        close.clicked.connect(self.close)
        header.addWidget(close)
        layout.addLayout(header)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.meters = []
        for key in SERVICES:
            card = Meter(key, quotas)
            card.clicked.connect(lambda checked=False, m=card: self.configure(m))
            self.meters.append(card)
            cards.addWidget(card)
        layout.addLayout(cards)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("今天有什麼想記下來？")
        self.editor.setAccessibleName("隨手記")
        self.editor.setTabChangesFocus(True)
        layout.addWidget(self.editor, 1)
        footer = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName("status")
        self.count = QLabel()
        self.count.setObjectName("count")
        footer.addWidget(self.status)
        footer.addStretch()
        footer.addWidget(self.count)
        self.copy = QPushButton("複製全文")
        self.copy.clicked.connect(self.copy_note)
        footer.addWidget(self.copy)
        layout.addLayout(footer)

        self.autosave = QTimer(self, singleShot=True, interval=350)
        self.autosave.timeout.connect(self.flush)
        self.copied = QTimer(self, singleShot=True, interval=1500)
        self.copied.timeout.connect(lambda: self.copy.setText("複製全文"))
        self.save_key = QShortcut(QKeySequence.Save, self, activated=self.flush)
        self.dismiss = QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)
        try:
            self.editor.setPlainText(path.read_text(encoding="utf-8"))
            self.status.setText("已存於本機")
        except FileNotFoundError:
            self.status.setText("自動儲存於本機")
        except (OSError, UnicodeError):
            self.editor.setReadOnly(True)
            self.status.setText("無法讀取，已保護原始檔案")
        self.editor.document().setModified(False)
        self.editor.textChanged.connect(self.edited)
        self.update_count()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(7, 5, -7, -9)
        for i in range(6, 0, -1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(56, 30, 85, 5 + (6 - i)))
            p.drawRoundedRect(rect.adjusted(-i, 2 - i, i, 2 + i), 23 + i, 23 + i)
        gradient = QLinearGradient(0, 0, self.width() * 0.5, self.height())
        gradient.setColorAt(0, QColor("#f2e9ff"))
        gradient.setColorAt(0.52, QColor("#faf8ff"))
        gradient.setColorAt(1, QColor("#f9f5fc"))
        p.setPen(QPen(QColor("#d0bde7"), 1))
        p.setBrush(gradient)
        p.drawRoundedRect(rect, 23, 23)

    def configure(self, meter):
        meter.hint.hide()
        dialog = QuotaDialog(meter.key, self.quotas, self)
        dialog.exec()
        dialog.deleteLater()

    def update_count(self):
        content = self.editor.toPlainText()
        self.count.setText(f"{len(content)} 字")
        self.copy.setEnabled(bool(content))

    def edited(self):
        self.status.setText("儲存中…")
        self.update_count()
        self.autosave.start()

    def flush(self):
        self.autosave.stop()
        if self.editor.isReadOnly():
            return True
        if not self.editor.document().isModified():
            self.status.setText("已存於本機" if self.path.exists() else "自動儲存於本機")
            return True
        data = self.editor.toPlainText().encode("utf-8")
        file = QSaveFile(str(self.path))
        if not (file.open(QIODevice.WriteOnly) and file.write(data) == len(data) and file.commit()):
            self.status.setText("無法儲存，請先複製")
            return False
        self.editor.document().setModified(False)
        self.status.setText("已存於本機")
        return True

    def copy_note(self):
        QApplication.clipboard().setText(self.editor.toPlainText())
        self.copy.setText("已複製")
        self.copied.start()

    def closeEvent(self, event):
        if not self.flush():
            event.ignore()

    def present(self, anchor):
        rect = screen_rect(anchor.center())
        x = anchor.left() - self.width() + 5
        if x < rect.left():
            x = anchor.right() - 4
        pos = QPoint(x, anchor.bottom() - self.height() + 1)
        self.move(clamp(pos, self.size(), rect))
        self.show()
        self.raise_()
        self.activateWindow()
        self.editor.setFocus()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 64:
            self.offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.offset is not None:
            point = event.globalPosition().toPoint()
            self.move(clamp(point - self.offset, self.size(), screen_rect(point)))

    def mouseReleaseEvent(self, event):
        self.offset = None
