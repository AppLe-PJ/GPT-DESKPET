"""Half-body Astra. Coordinates below use the original artwork's design space."""

import math
import sys
from functools import cache, lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from .common import ASSETS

WIDTH, HEIGHT = 1254, 1112
INK = QColor("#392341")
# The three islands in the transparent sheet. Astra faces us, so her right
# hand and mouse are on the viewer's left. The hair ornament stays on the right.
BUST = (130, 0, 995, 890)
MOUSE = (187, 980, 264, 274)
KEYS = (700, 970, 383, 284)


@cache
def atlas():
    image = QPixmap(str(ASSETS / "desk" / "astra.png"))
    if image.isNull():
        raise RuntimeError("Missing desk artwork")
    return image


def register_keyboard(hwnd):
    """Route keyboard activity to the visible desk window, or unregister on None.

    Only the keyboard usage targets this window. WM_INPUT itself is enough to
    animate the hand, so we never request a raw keystroke or its contents.
    """
    import ctypes

    class RawInputDevice(ctypes.Structure):
        _fields_ = [
            ("usage_page", ctypes.c_uint16),
            ("usage", ctypes.c_uint16),
            ("flags", ctypes.c_uint32),
            ("target", ctypes.c_void_p),
        ]

    # Generic Desktop / Keyboard, RIDEV_INPUTSINK or RIDEV_REMOVE.
    device = RawInputDevice(0x01, 0x06, 0x100 if hwnd is not None else 0x01, hwnd)
    return bool(
        ctypes.windll.user32.RegisterRawInputDevices(ctypes.byref(device), 1, ctypes.sizeof(device))
    )


def keyboard_activity(message):
    from ctypes.wintypes import MSG

    return MSG.from_address(int(message)).message == 0x00FF  # WM_INPUT


def pointer():
    """Sample only current pointer state while the visible desk is animating."""
    pos = QCursor.pos()
    bounds = QGuiApplication.primaryScreen().virtualGeometry()
    if sys.platform == "win32":
        import ctypes

        # Only the high bit (currently down) of the two mouse buttons.
        down = ctypes.windll.user32.GetAsyncKeyState
        left = bool(down(0x01) & 0x8000)
        right = bool(down(0x02) & 0x8000)
    else:
        buttons = QGuiApplication.mouseButtons()
        left = bool(buttons & Qt.LeftButton)
        right = bool(buttons & Qt.RightButton)
    return (
        axis(pos.x(), bounds.left(), bounds.width()),
        axis(pos.y(), bounds.top(), bounds.height()),
        left,
        right,
    )


def axis(value, origin, extent):
    if extent <= 1:
        return 0.0
    return max(-1.0, min(1.0, 2 * (value - origin) / (extent - 1) - 1))


class HandMotion:
    """A damped mouse wrist and an independent, short keyboard stroke."""

    def __init__(self):
        self.x = self.y = self.tilt = 0.0
        self.left = self.right = self.key = 0.0

    def type_tap(self):
        # Coalesce closely spaced press/release notifications. Repeated typing
        # must let the sleeve rise between strokes instead of holding it down.
        if self.key <= 0.15:
            self.key = 1.0

    def step(self, dt, x, y, left, right):
        follow = 1 - math.exp(-19 * dt)
        self.tilt += (max(-1, min(1, (x - self.x) * 2)) - self.tilt) * follow
        self.x += (x - self.x) * follow
        self.y += (y - self.y) * follow
        # Even a one-frame press has a short, visible release.
        release = math.exp(-15 * dt)
        self.left = 1.0 if left else self.left * release
        self.right = 1.0 if right else self.right * release
        self.key = max(0.0, self.key - dt * 7)

    def wrist(self):
        # At standard size the whole desktop maps to just 19 x 7 logical pixels.
        return QPointF(369 + self.x * 56, 908 + self.y * 21 + 6 * max(self.left, self.right))


def gradient(y1, y2, top, bottom):
    fill = QLinearGradient(0, y1, 0, y2)
    fill.setColorAt(0, QColor(top))
    fill.setColorAt(1, QColor(bottom))
    return fill


def table(p):
    """A shallow, rounded desktop with a lavender bevel and a separate mouse mat."""
    surface = QPainterPath(QPointF(163, 851))
    surface.lineTo(1091, 851)
    surface.quadTo(1126, 851, 1142, 875)
    surface.lineTo(1217, 1012)
    surface.quadTo(1244, 1060, 1181, 1060)
    surface.lineTo(73, 1060)
    surface.quadTo(10, 1060, 37, 1012)
    surface.lineTo(112, 875)
    surface.quadTo(128, 851, 163, 851)
    p.setPen(QPen(INK, 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(gradient(1040, 1090, "#ede1fa", "#beaad8"))
    p.drawPath(surface.translated(0, 28))
    p.setBrush(gradient(851, 1060, "#d7c5ed", "#fffaff"))
    p.drawPath(surface)
    p.setPen(QPen(QColor("#ac91c7"), 5))
    p.setBrush(QColor("#e6dafa"))
    p.drawRoundedRect(QRectF(133, 867, 474, 176), 56, 56)


def sleeve(p, shoulder, wrist):
    """The flared cloth bridges a fixed shoulder and a moving cuff."""
    delta = wrist - shoulder
    length = math.hypot(delta.x(), delta.y())
    p.save()
    p.translate(shoulder)
    p.rotate(math.degrees(math.atan2(delta.y(), delta.x())))
    path = QPainterPath(QPointF(-24, -56))
    path.quadTo(length * 0.45, -83, length, -75)
    path.lineTo(length, 75)
    path.quadTo(length * 0.4, 95, -24, 56)
    path.cubicTo(-76, 34, -76, -29, -24, -56)
    p.setPen(QPen(INK, 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(gradient(-66, 86, "#fffaff", "#d1bdeb"))
    p.drawPath(path)
    p.restore()


@lru_cache(maxsize=24)
def part(rect, pixel_width):
    # Smooth downsampling once at device resolution keeps fine outlines legible.
    return atlas().copy(*rect).scaledToWidth(pixel_width, Qt.SmoothTransformation)


def draw_part(p, rect, x, y, width, scale):
    image = part(rect, round(width * scale))
    p.drawPixmap(QRectF(x, y, width, width * rect[3] / rect[2]), image, QRectF(image.rect()))


def accent(p, x, y, pressure):
    if pressure < 0.05:
        return
    p.save()
    p.translate(x, y)
    p.setOpacity(pressure)
    p.setPen(QPen(QColor("#8762ac"), 12, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(0, 0, 23, -24)
    p.drawLine(16, 32, 48, 27)
    p.restore()


def keyboard(p, pixels, tap):
    # The palm overlaps the top row of keycaps. Keep the board on the desk and
    # move just the sleeve and fingers over it on each keystroke.
    if tap < 0.5:
        draw_part(p, KEYS, 651, 710, 421, pixels)
        return
    p.save()
    p.setClipRect(QRectF(645, 873, 440, 158))
    draw_part(p, KEYS, 651, 710, 421, pixels)
    # A small travel shadow makes the key press readable on the smallest pet.
    p.setOpacity(tap / 20)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#9476b3"))
    p.drawRoundedRect(QRectF(789, 946, 136, 34), 8, 8)
    p.setBrush(gradient(954, 978, "#d5c0ee", "#f4edff"))
    p.drawRoundedRect(QRectF(790, 953, 134, 26), 7, 7)
    p.restore()
    p.save()
    p.translate(0, tap)
    # Trace the hem past the keycaps so the rounded cuff is never cut flat.
    palm = QPainterPath(QPointF(645, 700))
    palm.lineTo(1085, 700)
    palm.lineTo(1085, 905)
    palm.lineTo(1032, 905)
    palm.quadTo(1013, 878, 996, 883)
    palm.quadTo(969, 893, 936, 882)
    palm.lineTo(917, 878)
    palm.lineTo(645, 876)
    palm.closeSubpath()
    palm.setFillRule(Qt.WindingFill)
    palm.addRoundedRect(QRectF(795, 842, 116, 76), 15, 15)
    p.setClipPath(palm)
    draw_part(p, KEYS, 651, 710, 421, pixels)
    p.restore()


def draw_desk(p, size, motion, bob):
    """Render a single pose without changing the system pointer."""
    scale = size.width() / WIDTH
    pixels = scale * p.device().devicePixelRatioF()
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(scale, size.height() / HEIGHT)
    offset = 8 + bob / scale
    draw_part(p, BUST, BUST[0], offset, BUST[2], pixels)
    table(p)

    wrist = motion.wrist()
    pressure = min(1.0, motion.key * 1.6)
    tap = pressure * 20
    sleeve(p, QPointF(469, 800), wrist + QPointF(44, -64))
    sleeve(p, QPointF(779, 801), QPointF(897, 835 + tap))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(70, 35, 89, 42))
    p.drawEllipse(QRectF(644, 983, 435, 51))
    p.drawEllipse(QRectF(wrist.x() - 83, wrist.y() + 78, 166, 27))

    keyboard(p, pixels, tap)
    accent(p, 1062, 796, pressure)
    p.translate(wrist)
    p.rotate(-motion.x * 5 - motion.tilt * 3 + (motion.left - motion.right) * 3)
    draw_part(p, MOUSE, -96, -182, 270, pixels)
    p.scale(-1, 1)
    accent(p, 115, -70, max(motion.left, motion.right))
    p.restore()
