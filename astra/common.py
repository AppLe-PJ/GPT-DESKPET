from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FLOATING = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
MENU_STYLE = """
QMenu {background: #ffffff; color: #363636; border: 1px solid #d9d9d9;
       padding: 5px; font-size: 14px;}
QMenu::item {padding: 6px 19px; border-radius: 5px;}
QMenu::item:selected {background: #ededed; color: #222222;}
QMenu::separator {height: 1px; background: #e4e4e4; margin: 4px 6px;}
"""


def screen_rect(point: QPoint) -> QRect:
    screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
    return screen.availableGeometry()


def clamp(point: QPoint, size: QSize, rect: QRect) -> QPoint:
    """Constrain a window, including screens left of or above the primary."""
    return QPoint(
        max(rect.left(), min(point.x(), rect.right() + 1 - size.width())),
        max(rect.top(), min(point.y(), rect.bottom() + 1 - size.height())),
    )


class WindowDrag:
    """Keep the initial grab point and distinguish a click from a window drag."""

    def __init__(self, window, point):
        self.start = point
        self.offset = point - window.pos()
        self.moved = False

    def update(self, window, point):
        if not self.moved:
            distance = (point - self.start).manhattanLength()
            if distance < QGuiApplication.styleHints().startDragDistance():
                return False
            self.moved = True
        window.move(clamp(point - self.offset, window.size(), screen_rect(point)))
        return True
