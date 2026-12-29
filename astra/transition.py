"""Small non-interactive window for the brief trip between Astra and the dock."""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from .common import FLOATING


class FoldTransition(QWidget):
    def __init__(self):
        super().__init__(None, FLOATING | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.motion = QPropertyAnimation(self, b"geometry", self)
        self.motion.setDuration(240)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.finished.connect(self.hide)

    def shrink(self, pet, dock):
        self.motion.stop()
        if pet.desk_mode:
            pet.fold_button.hide()
            self.image = pet.grab()
            start = pet.geometry()
        else:
            self.image = pet.sprites[pet.mood]
            padding = round(pet.width() * 0.05)
            start = pet.geometry().adjusted(padding, padding, -padding, -padding)
        target = QRect(0, 0, 20, round(20 * start.height() / start.width()))
        target.moveCenter(dock.geometry().center())
        self.motion.setStartValue(start)
        self.motion.setEndValue(target)
        self.setGeometry(start)
        self.show()
        self.motion.start()

    def cancel(self):
        self.motion.stop()
        self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(min(1.0, max(0.0, (self.width() - 20) / 70)))
        p.drawPixmap(self.rect(), self.image)
