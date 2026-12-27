from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FLOATING = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
MENU_STYLE = """
QMenu {background: #fffaff; color: #483657; border: 1px solid #ddd1e7;
       padding: 5px; font-size: 14px;}
QMenu::item {padding: 6px 19px; border-radius: 5px;}
QMenu::item:selected {background: #eee3fb; color: #603b8a;}
QMenu::separator {height: 1px; background: #e7daef; margin: 4px 6px;}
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
