from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest

from astra.behavior import LINES
from astra.common import clamp


def test_all_sprites(pet):
    assert len(pet.sprites) == 10
    for pix in pet.sprites.values():
        assert pix.hasAlphaChannel()
        assert pix.size() == QSize(1254, 1254)


def test_reaction_and_double_click(pet):
    QTest.mouseClick(pet, Qt.LeftButton)
    QTest.qWait(pet.click.interval() + 85)
    assert pet.mood in LINES
    assert pet.speech.isVisible()
    activated = []
    pet.activated.connect(lambda: activated.append(True))
    QTest.mouseClick(pet, Qt.LeftButton)
    QTest.mouseDClick(pet, Qt.LeftButton)
    assert activated == [True]
    assert not pet.click.isActive()
    assert not pet.speech.isVisible()


def test_lift_shake_release(pet, settings):
    center = pet.rect().center()
    origin = pet.mapToGlobal(center)
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    QTest.qWait(300)
    assert pet.carrying and pet.mood == "nervous"
    for dx in [85, -60, 90]:
        point = origin + QPoint(dx, 0)
        event = QMouseEvent(
            QEvent.MouseMove,
            QPointF(pet.mapFromGlobal(point)),
            QPointF(point),
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        pet.mouseMoveEvent(event)
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center)
    assert pet.mood == "dizzy" and not pet.carrying
    assert not pet.click.isActive()
    assert settings.value("position") == QPoint(290, 200)


def test_clamp_negative_monitor():
    bounds = QRect(-1600, 0, 1600, 800)
    assert clamp(QPoint(-100, -50), QSize(144, 144), bounds) == QPoint(-144, 0)
