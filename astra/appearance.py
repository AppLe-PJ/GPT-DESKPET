"""Fonts and window controls shared by Astra's translucent windows."""

from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QAbstractButton, QComboBox, QWidget

from .common import ASSETS

FONT_FILES = ("Nunito-Medium.ttf", "Nunito-Bold.ttf", "Nunito-ExtraBold.ttf", "Huninn-Regular.ttf")


@cache
def sprite(mood):
    """The pet and the gallery share the same original-resolution artwork."""
    pix = QPixmap(str(ASSETS / "astra" / f"{mood}.png"))
    if pix.isNull():
        raise RuntimeError(f"Missing sprite: {mood}")
    return pix


def configure_fonts(app):
    """Use application-private fonts. Keep platform fallbacks for missing characters."""
    families = []
    loaded = True
    for filename in FONT_FILES:
        font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / filename))
        if font_id < 0:
            loaded = False
            continue
        names = QFontDatabase.applicationFontFamilies(font_id)
        if names and names[0] not in families:
            families.append(names[0])
    font = QFont()
    font.setFamilies(
        [*families, "Microsoft JhengHei UI", "Noto Sans CJK TC", "PingFang TC", "sans-serif"]
    )
    font.setPixelSize(14)
    font.setWeight(QFont.Medium)
    # RGB subpixel masks create coloured fringes when Windows composites transparent surfaces.
    font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias | QFont.PreferOutline)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    return loaded


class Sparkle(QWidget):
    """The title mark is independent of the system symbol font."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(20, 22)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(QRectF(self.rect()).center())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#545454"))
        star = QPainterPath(QPointF(0, -10))
        star.quadTo(1.5, -1.5, 9.5, 0)
        star.quadTo(1.5, 1.5, 0, 10)
        star.quadTo(-1.5, 1.5, -9.5, 0)
        star.quadTo(-1.5, -1.5, 0, -10)
        p.drawPath(star)


def draw_chevron(painter, radius):
    """Draw a right-pointing chevron about the local origin."""
    arrow = QPainterPath(QPointF(-radius / 2, -radius))
    arrow.lineTo(radius / 2, 0)
    arrow.lineTo(-radius / 2, radius)
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(arrow)


class SourcePicker(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#555555"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.translate(self.width() - 16, self.height() / 2)
        p.rotate(90)
        draw_chevron(p, 4)


class WindowButton(QAbstractButton):
    """Center each stroke on the button, independently of glyph baselines and display scale."""

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.setObjectName(kind)
        self.setCursor(Qt.PointingHandCursor)
        if kind == "fold":
            self.setFixedSize(64, 28)
            self.setText("收起")
        elif kind == "gallery":
            self.setFixedSize(64, 28)
            self.setCheckable(True)
            self.setText("預覽")
            self.setToolTip("預覽表情與台詞")
        elif kind == "close":
            self.setFixedSize(28, 28)
            self.setAccessibleName("關閉記事本")
        else:
            self.setFixedSize(26, 26)
            self.setAccessibleName("收起到右側")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        box = QRectF(self.rect())
        kind = self.objectName()
        active = self.underMouse() or self.hasFocus()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#d7d7d7" if self.isDown() else "#e2e2e2" if active else "#ebebeb"))
        if kind == "floatFold":
            p.setPen(QPen(QColor("#bcbcbc"), 1))
            if not self.isDown():
                p.setBrush(QColor("#efefef" if active else "#ffffff"))
            p.drawEllipse(box.adjusted(0.75, 0.75, -0.75, -0.75))
        elif kind in {"fold", "gallery"} or active:
            p.drawRoundedRect(box, 9, 9)

        center = box.center()
        if kind == "fold":
            p.setPen(QColor("#363636"))
            p.drawText(box.adjusted(0, 0, -14, 0), Qt.AlignCenter, self.text())
            center += QPointF(16, 0)
        elif kind == "gallery":
            p.setPen(QColor("#363636"))
            p.drawText(box.adjusted(18, 0, 0, 0), Qt.AlignCenter, self.text())
            center -= QPointF(16, 0)
        p.translate(center)
        p.setPen(
            QPen(
                QColor("#444444"),
                1.8 if kind == "floatFold" else 1.6,
                Qt.SolidLine,
                Qt.RoundCap,
                Qt.RoundJoin,
            )
        )
        if kind == "gallery":
            if self.isChecked():
                p.rotate(180)
                draw_chevron(p, 4)
            else:
                eye = QPainterPath(QPointF(-7, 0))
                eye.cubicTo(-3.5, -6, 3.5, -6, 7, 0)
                eye.cubicTo(3.5, 6, -3.5, 6, -7, 0)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor("#444444"), 1.25))
                p.drawPath(eye)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#444444"))
                p.drawEllipse(QPointF(), 2, 2)
        elif kind == "close":
            p.drawLine(-4, -4, 4, 4)
            p.drawLine(-4, 4, 4, -4)
        else:
            draw_chevron(p, 3.5 if kind == "fold" else 4.5)
