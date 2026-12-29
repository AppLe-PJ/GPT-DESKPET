from pathlib import Path

from PySide6.QtCore import QIODevice, QPoint, QRectF, QSaveFile, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QKeySequence,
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
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from .appearance import Sparkle, WindowButton
from .common import FLOATING, WindowDrag, clamp, screen_rect
from .gallery import Gallery
from .meters import Meter, QuotaDialog
from .quota import SERVICES
from .work_ui import WorkRow

STYLE = """
QLabel {color:#343434; background: transparent;}
#name {font-size:26px; font-weight:800; color:#262626;}
#subtitle {font-size:15px; color:#555555;}
#status, #count {font-size:13px; color:#616161;}
QPlainTextEdit {color:#303030; background:white; border:1px solid #dedede;
                border-radius:15px; padding:10px; font-size:16px;
                selection-background-color:#525252; selection-color:white;}
QPlainTextEdit:focus {border:1px solid #bcbcbc;}
QPushButton {border:none; padding:5px 8px; border-radius:8px; color:#353535;
             background:transparent; font-size:14px;}
QPushButton:hover, QPushButton:focus {background:#e7e7e7;}
QPushButton:disabled {color:#757575;}
QScrollBar:vertical {width:6px; margin:8px 0; background:transparent;}
QScrollBar::handle:vertical {min-height:20px; background:#c5c5c5; border-radius:3px;}
QScrollBar::add-line, QScrollBar::sub-line {height:0;}
"""


class Notebook(QWidget):
    fold = Signal()
    play = Signal(str, str)

    def __init__(self, path: Path, quotas):
        super().__init__(None, FLOATING)
        self.path, self.quotas = path, quotas
        self.drag = None
        self.detached = False
        self.on_left = True
        self.quiet = False
        self.setWindowTitle("Astra · 隨手記")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedSize(388, 426)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 23, 26, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.setSpacing(7)
        header.addWidget(Sparkle())
        title = QLabel("Astra")
        title.setObjectName("name")
        header.addWidget(title)
        self.subtitle = QLabel("隨手記")
        self.subtitle.setObjectName("subtitle")
        header.addWidget(self.subtitle)
        header.addStretch()
        self.preview_button = WindowButton("gallery")
        self.preview_button.toggled.connect(self.switch_page)
        header.addWidget(self.preview_button)
        fold = WindowButton("fold")
        fold.setToolTip("縮到螢幕右側")
        fold.clicked.connect(self.fold)
        header.addWidget(fold)
        close = WindowButton("close")
        close.setToolTip("關閉記事本  Esc")
        close.clicked.connect(self.close)
        header.addWidget(close)
        layout.addLayout(header)

        self.pages = QStackedLayout()
        layout.addLayout(self.pages, 1)
        self.gallery = None
        journal = QWidget()
        self.pages.addWidget(journal)
        body = QVBoxLayout(journal)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.meters = []
        for key in SERVICES:
            card = Meter(key, quotas)
            card.clicked.connect(lambda checked=False, m=card: self.configure(m))
            self.meters.append(card)
            cards.addWidget(card)
        body.addLayout(cards)
        self.work = WorkRow()
        body.addWidget(self.work)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("今天有什麼想記下來？")
        self.editor.setAccessibleName("隨手記")
        self.editor.setTabChangesFocus(True)
        body.addWidget(self.editor, 1)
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
        body.addLayout(footer)

        self.autosave = QTimer(self, singleShot=True, interval=350)
        self.autosave.timeout.connect(self.flush)
        self.copied = QTimer(self, singleShot=True, interval=1500)
        self.copied.timeout.connect(lambda: self.copy.setText("複製全文"))
        self.save_key = QShortcut(QKeySequence.Save, self, activated=self.flush)
        self.dismiss = QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.back_or_close)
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
            p.setBrush(QColor(0, 0, 0, 4 + (6 - i)))
            p.drawRoundedRect(rect.adjusted(-i, 2 - i, i, 2 + i), 23 + i, 23 + i)
        p.setPen(QPen(QColor("#cccccc"), 1))
        p.setBrush(QColor("#f7f7f7"))
        p.drawRoundedRect(rect, 23, 23)

    def set_quiet(self, quiet):
        self.quiet = quiet
        if self.gallery is not None:
            self.gallery.set_quiet(quiet)

    def switch_page(self, preview):
        if preview and self.gallery is None:
            self.gallery = Gallery()
            self.gallery.set_quiet(self.quiet)
            self.gallery.play.connect(self.play)
            self.pages.addWidget(self.gallery)
        self.subtitle.setText("表情集" if preview else "隨手記")
        self.preview_button.setText("返回" if preview else "預覽")
        self.preview_button.setToolTip("回到隨手記  Esc" if preview else "預覽表情與台詞")
        self.pages.setCurrentIndex(1 if preview else 0)
        if not preview:
            self.editor.setFocus()

    def back_or_close(self):
        if self.preview_button.isChecked():
            self.preview_button.setChecked(False)
        else:
            self.close()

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
        else:
            self.preview_button.setChecked(False)

    def follow(self, anchor):
        """Keep the note by Astra without stealing focus or resetting the editor."""
        if self.detached:
            return
        rect = screen_rect(anchor.center())
        left = anchor.left() - rect.left()
        right = rect.right() - anchor.right()
        # Stay on the same side until that side runs out of room.
        need = self.width() - 5
        if self.on_left and left < need and right > left:
            self.on_left = False
        elif not self.on_left and right < need and left > right:
            self.on_left = True
        x = anchor.left() - need if self.on_left else anchor.right() - 4
        y = anchor.bottom() - self.height() + 1
        if max(left, right) < need:
            # On narrower screens, prefer a free spot above or below the pet.
            if anchor.top() - rect.top() >= self.height():
                x, y = anchor.center().x() - self.width() // 2, anchor.top() - self.height()
            elif rect.bottom() - anchor.bottom() >= self.height():
                x, y = anchor.center().x() - self.width() // 2, anchor.bottom() + 1
        self.move(clamp(QPoint(x, y), self.size(), rect))

    def present(self, anchor):
        self.drag = None
        self.detached = False
        self.on_left = True
        self.follow(anchor)
        self.show()
        self.raise_()
        self.activateWindow()
        self.editor.setFocus()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 64:
            self.drag = WindowDrag(self, event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.drag and self.drag.update(self, event.globalPosition().toPoint()):
            self.detached = True

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag = None
