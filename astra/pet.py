"""Transparent desktop window. All mouse distances are device-independent pixels."""

import math
import random
from time import monotonic

from PySide6.QtCore import QEvent, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import desk
from .appearance import WindowButton, sprite
from .behavior import DIZZY, LANDING, MOODS, Shake, reaction
from .common import FLOATING, MENU_STYLE, clamp, screen_rect


class Speech(QWidget):
    def __init__(self, parent):
        super().__init__(parent, FLOATING | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        font = QFont(self.font())
        font.setPixelSize(15)
        self.setFont(font)

    def say(self, anchor, text):
        self.text = text
        self.resize(self.fontMetrics().horizontalAdvance(text) + 42, 56)
        screen = screen_rect(anchor.center())
        self.above = anchor.top() - self.height() >= screen.top()
        y = anchor.top() - self.height() + 4 if self.above else anchor.bottom() - 3
        target = QPoint(anchor.center().x() - self.width() // 2, y)
        self.move(clamp(target, self.size(), screen))
        self.tip = max(22, min(self.width() - 22, anchor.center().x() - self.x()))
        self.show()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        box = QRectF(2, 2 if self.above else 11, self.width() - 4, 42)
        outline = QPainterPath()
        outline.addRoundedRect(box, 18, 18)
        y = box.bottom() if self.above else box.top()
        tip = QPainterPath()
        tip.moveTo(self.tip - 8, y)
        tip.lineTo(self.tip, y + (8 if self.above else -8))
        tip.lineTo(self.tip + 8, y)
        tip.closeSubpath()
        p.setPen(QPen(QColor("#bdbdbd"), 1.25))
        p.setBrush(QColor("#ffffff"))
        p.drawPath(outline.united(tip))
        p.setPen(QColor("#333333"))
        p.drawText(box, Qt.AlignCenter, self.text)


class Pet(QWidget):
    activated = Signal()
    placement_changed = Signal()
    mode_changed = Signal(bool)
    fold = Signal()
    exit_requested = Signal()
    SIZES = (144, 208, 272)

    def __init__(self, settings):
        super().__init__(None, FLOATING)
        self.settings = settings
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Astra")
        self.tracking = self.native_typing = False
        self.desk_mode = settings.value("deskMode", False, type=bool)
        self.motion = desk.HandMotion()
        self.setCursor(Qt.OpenHandCursor)
        self.speech = Speech(self)
        self.preview = {}
        self.sprites = {mood: sprite(mood) for mood in MOODS}
        self.mood = "idle"
        self.last_mood = ""
        self.start = None
        self.carrying = self.dizzy = False
        self.frame_time = monotonic()
        self.animation = QTimer(self)
        self.animation.timeout.connect(self.step)
        self.hold = QTimer(self, singleShot=True, interval=250)
        self.hold.timeout.connect(self.pick_up)
        self.click = QTimer(self, singleShot=True, interval=QApplication.doubleClickInterval())
        self.click.timeout.connect(self.react)
        self.rest = QTimer(self, singleShot=True, interval=3200)
        self.rest.timeout.connect(self.finish_speech)
        self.work_speaking = False
        self.next_line = None
        self.fold_button = WindowButton("floatFold", self)
        self.fold_button.setToolTip("收起到右側")
        self.fold_button.clicked.connect(self.fold)
        self.fold_button.hide()
        size = settings.value("size", 208, type=int)
        self.resize_pet(size if size in self.SIZES else 208)
        rect = QApplication.primaryScreen().availableGeometry()
        default = rect.bottomRight() - QPoint(self.width() + 32, self.height() + 18)
        self.move(settings.value("position", default, type=QPoint))
        self.fit_screen()
        self.menu = self.build_menu()
        # Migrate the first preview once. Preserve the visible position, not the lock.
        if settings.contains("pinned"):
            if settings.value("pinned", False, type=bool):
                screen_name = settings.value("pinScreen", "", type=str)
                monitor = next((m for m in QApplication.screens() if m.name() == screen_name), None)
                self.place_in_corner(
                    monitor.availableGeometry() if monitor else screen_rect(self.geometry().center())
                )
            settings.remove("pinned")
            settings.remove("pinScreen")
            self.save_position()

    def save_position(self):
        self.settings.setValue("position", self.pos())
        self.settings.setValue("size", self.width())
        self.settings.setValue("deskMode", self.desk_mode)
        self.settings.sync()

    def fit_screen(self):
        self.move(clamp(self.pos(), self.size(), screen_rect(self.geometry().center())))

    def place_in_corner(self, area):
        target = area.bottomRight() - self.rect().bottomRight()
        self.move(clamp(target, self.size(), area))

    def move_to_corner(self):
        self.relax()
        self.place_in_corner(screen_rect(self.geometry().center()))
        self.save_position()

    def moveEvent(self, event):
        self.placement_changed.emit()

    def set_desk_mode(self, enabled):
        if enabled == self.desk_mode or self.carrying:
            return
        self.desk_mode = enabled
        self.mode_action.setChecked(enabled)
        self.talk_action.setVisible(not enabled)
        self.click.stop()
        self.track_input(enabled and self.isVisible())
        self.motion = desk.HandMotion()
        self.animation.setInterval(16 if enabled else 40)
        self.relax()
        self.choose_size(self.width())
        self.mode_changed.emit(enabled)

    def resize_pet(self, size):
        height = round(size * desk.HEIGHT / desk.WIDTH) if self.desk_mode else size
        self.setFixedSize(size, height)
        self.fold_button.move(size - 29, 5)

    def change_size(self, size):
        anchor = self.geometry().center()
        area = screen_rect(anchor)
        at_corner = self.geometry().bottomRight() == area.bottomRight()
        self.resize_pet(size)
        if at_corner:
            self.place_in_corner(area)
        else:
            self.move(clamp(anchor - self.rect().center(), self.size(), area))
        self.speech.hide()
        self.update()

    def enterEvent(self, event):
        if not self.carrying:
            self.fold_button.show()
            self.update()

    def leaveEvent(self, event):
        self.fold_button.hide()

    def track_input(self, active):
        if self.tracking == active:
            return
        self.tracking = active
        app = QApplication.instance()
        if active:
            self.native_typing = app.platformName() == "windows" and desk.register_keyboard(
                int(self.winId())
            )
            if not self.native_typing:
                app.installEventFilter(self)
        elif self.native_typing:
            desk.register_keyboard(None)
            self.native_typing = False
        else:
            app.removeEventFilter(self)

    def nativeEvent(self, event_type, message):
        if (
            getattr(self, "native_typing", False)
            and event_type == b"windows_generic_MSG"
            and desk.keyboard_activity(message)
        ):
            self.motion.type_tap()
        # Let Qt and Windows process the original message normally.
        return False, 0

    def eventFilter(self, watched, event):
        # Local fallback for Qt platforms without Windows keyboard notifications.
        if self.tracking and event.type() == QEvent.KeyPress:
            self.motion.type_tap()
        return False

    def showEvent(self, event):
        self.track_input(self.desk_mode)
        self.frame_time = monotonic()
        self.animation.start(16 if self.desk_mode else 40)

    def hideEvent(self, event):
        self.track_input(False)
        self.animation.stop()
        self.hold.stop()
        self.click.stop()
        self.start = None
        self.carrying = False
        self.setCursor(Qt.OpenHandCursor)
        self.motion = desk.HandMotion()
        self.relax()

    def step(self):
        now = monotonic()
        dt = min(0.04, now - self.frame_time)
        self.frame_time = now
        if self.tracking:
            self.motion.step(dt, *desk.pointer())
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.fold_button.isVisible():
            # On Windows, fully transparent pixels pass mouse events through to
            # the desktop. Bridge the small gap from the horns to the button.
            p.fillRect(self.width() // 2, 0, self.width() // 2, self.height() // 2, QColor(0, 0, 0, 1))
        side = self.width()
        bob = 0 if self.carrying else 1.8 * math.sin(self.frame_time * 2.2)
        if self.desk_mode:
            desk.draw_desk(p, self.size(), self.motion, bob)
            return
        p.translate(0, bob)
        pixels = round(side * 0.9 * self.devicePixelRatioF())
        pix = self.preview.get(self.mood)
        if pix is None or pix.width() != pixels:
            pix = self.sprites[self.mood].scaledToWidth(pixels, Qt.SmoothTransformation)
            self.preview[self.mood] = pix
        p.drawPixmap(QRectF(side * 0.05, side * 0.05, side * 0.9, side * 0.9), pix, QRectF(pix.rect()))

    def work_reaction(self, line):
        if self.desk_mode:
            return
        if line is None:
            if self.work_speaking:
                self.relax()
            return
        if not self.isVisible() or self.start is not None or self.carrying or self.click.isActive():
            return
        if self.rest.isActive():
            # Coalesce bursts and never interrupt a reaction to a mouse gesture.
            if self.work_speaking:
                self.next_line = line
            return
        self.speak(*line)
        self.work_speaking = True

    def finish_speech(self):
        line = self.next_line
        self.relax()
        if line:
            self.work_reaction(line)

    def relax(self):
        self.work_speaking = False
        self.next_line = None
        self.rest.stop()
        self.mood = "idle"
        self.speech.hide()
        self.update()

    def speak(self, mood, text):
        if self.desk_mode:
            return
        self.work_speaking = False
        self.next_line = None
        self.mood = mood
        self.speech.say(self.geometry(), text)
        self.rest.start()
        self.update()

    def preview_reaction(self, mood, text):
        if not self.isVisible() or self.start is not None or self.carrying or self.click.isActive():
            return
        if mood == "idle":
            self.relax()
        else:
            self.speak(mood, text)

    def react(self):
        if self.desk_mode:
            return
        self.last_mood, text = reaction(self.last_mood)
        self.speak(self.last_mood, text)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.click.stop()
        self.start = event.globalPosition().toPoint()
        self.offset = self.start - self.pos()
        if not self.desk_mode:
            self.shake = Shake(self.start.x(), self.start.y())
        self.dizzy = False
        self.hold.start()

    def pick_up(self):
        self.hold.stop()
        self.track_input(False)
        self.relax()
        self.setCursor(Qt.ClosedHandCursor)
        self.fold_button.hide()
        self.carrying = True
        if not self.desk_mode:
            self.mood = "nervous"

    def mouseMoveEvent(self, event):
        if self.start is None:
            return
        point = event.globalPosition().toPoint()
        if not self.carrying:
            if (point - self.start).manhattanLength() < QApplication.startDragDistance():
                return
            self.pick_up()
        self.move(clamp(point - self.offset, self.size(), screen_rect(point)))
        if not self.desk_mode and self.shake.feed(monotonic(), point.x(), point.y()):
            self.dizzy = True
            self.mood = "dizzy"

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self.start is None:
            return
        self.start = None
        self.hold.stop()
        if not self.carrying:
            if not self.desk_mode:
                self.click.start()
            return
        self.carrying = False
        self.setCursor(Qt.OpenHandCursor)
        self.save_position()
        if self.desk_mode:
            self.track_input(self.isVisible())
            return
        if self.dizzy:
            self.speak("dizzy", random.choice(DIZZY))
        else:
            self.speak("surprised", random.choice(LANDING))

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.click.stop()
            self.hold.stop()
            self.start = None
            self.relax()
            self.activated.emit()

    def build_menu(self):
        # Keep the menu for this window's lifetime. Deferred deletion during
        # shutdown can otherwise race destruction of the parent window.
        menu = QMenu(self)
        menu.setStyleSheet(MENU_STYLE)
        menu.addAction("切換記事本", self.activated.emit)
        menu.addAction("收起到右側", self.fold.emit)
        self.talk_action = menu.addAction("跟 Astra 說話", self.react)
        self.talk_action.setVisible(not self.desk_mode)
        menu.addSeparator()
        menu.addAction("移動到右下角", self.move_to_corner)
        self.mode_action = menu.addAction("半身模式")
        self.mode_action.setCheckable(True)
        self.mode_action.setChecked(self.desk_mode)
        self.mode_action.triggered.connect(self.set_desk_mode)
        self.sizes = menu.addMenu("桌寵大小")
        for size, label in zip(self.SIZES, ("小", "標準", "大")):
            action = self.sizes.addAction(label)
            action.setCheckable(True)
            action.setChecked(self.width() == size)
            action.setData(size)
        self.sizes.triggered.connect(self.select_size)
        menu.addSeparator()
        menu.addAction("結束 Astra", self.exit_requested.emit)
        return menu

    def contextMenuEvent(self, event):
        if not self.carrying:
            self.menu.exec(event.globalPos())

    def select_size(self, action):
        self.choose_size(action.data())

    def choose_size(self, size):
        self.change_size(size)
        for action in self.sizes.actions():
            action.setChecked(action.data() == size)
        self.save_position()
        self.placement_changed.emit()
