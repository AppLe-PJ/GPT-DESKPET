from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from astra import desk
from astra.behavior import MOODS
from astra.pet import Pet


def action(menu, label):
    return next(a for a in menu.actions() if a.text() == label)


def test_pin_resize_restart_and_unlock_from_menu(pet, settings, app):
    pet.move(42, 51)
    free = pet.pos()
    corner = pet.screen().availableGeometry().bottomRight()
    menu = pet.menu
    assert not action(menu, "半身模式").isChecked()
    action(menu, "固定在右下角").trigger()
    assert pet.pinned and not pet.desk_mode
    assert pet.geometry().bottomRight() == corner
    action(menu, "半身模式").trigger()
    for size in pet.SIZES:
        selected = next(a for a in pet.sizes.actions() if a.data() == size)
        selected.trigger()
        assert selected.isChecked()
        assert pet.height() < pet.width() == size
        assert pet.geometry().bottomRight() == corner
    pet.close()

    other = Pet(settings)
    other.show()
    app.processEvents()
    assert other.pinned and other.geometry().bottomRight() == corner
    assert other.width() == pet.width()
    menu = other.menu
    assert action(menu, "半身模式").isChecked()
    action(menu, "解除固定").trigger()
    assert not other.pinned and other.desk_mode and other.pos() == free
    action(menu, "半身模式").trigger()
    assert other.width() == other.height()
    assert not settings.value("pinned", type=bool)
    assert not settings.value("deskMode", type=bool)
    other.close()


def test_pin_follows_changed_work_area_and_missing_screen(pet, monkeypatch):
    pet.set_pinned(True)
    pet.pin_screen = "disconnected"
    area = QRect(-1920, -220, 1920, 1025)
    monkeypatch.setattr("astra.pet.screen_rect", lambda point: area)
    pet.fit_screen()
    assert pet.geometry().bottomRight() == area.bottomRight()
    area.adjust(0, 0, -90, -48)
    pet.set_desk_mode(True)
    assert pet.geometry().bottomRight() == area.bottomRight()


def test_pin_prevents_drag_but_preserves_clicks(pet):
    pet.set_desk_mode(True)
    pet.set_pinned(True)
    fixed = pet.pos()
    center = pet.rect().center()
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    assert not pet.hold.isActive()
    pet.pick_up()
    QTest.mouseMove(pet, center - QPoint(36, 22))
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center - QPoint(36, 22))
    assert pet.pos() == fixed and not pet.carrying and not pet.click.isActive()
    QTest.mouseClick(pet, Qt.LeftButton)
    assert pet.click.isActive()
    activated = []
    pet.activated.connect(lambda: activated.append(True))
    QTest.mouseDClick(pet, Qt.LeftButton)
    assert activated == [True] and not pet.click.isActive()
    pet.set_pinned(False)
    start = pet.pos()
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    QTest.mouseMove(pet, center - QPoint(36, 22))
    assert pet.carrying and pet.pos() != start
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center)
    assert pet.mood == "surprised" and pet.animation.interval() == 16


def test_windows_reads_only_mouse_buttons_and_maps_virtual_desktop(monkeypatch):
    calls = []

    def read(button):
        calls.append(button)
        return {1: 0x8000, 2: 1}[button]

    bounds = QRect(-1920, -200, 3840, 1280)
    screen = SimpleNamespace(virtualGeometry=lambda: bounds)
    mouse = SimpleNamespace(GetAsyncKeyState=read)
    monkeypatch.setattr(desk, "QGuiApplication", SimpleNamespace(primaryScreen=lambda: screen))
    monkeypatch.setattr(desk, "QCursor", SimpleNamespace(pos=lambda: bounds.bottomLeft()))
    monkeypatch.setattr(desk, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr("ctypes.windll", SimpleNamespace(user32=mouse), raising=False)
    assert desk.pointer() == (-1.0, 1.0, True, False)
    assert calls == [1, 2]
    assert desk.axis(4000, -1920, 3840) == 1
    assert desk.axis(4, 1, 1) == 0


@pytest.mark.parametrize("x,y", [(-1, -1), (-1, 1), (1, -1), (1, 1)])
def test_mouse_reach_and_tap(x, y):
    hand = desk.HandMotion()
    center = hand.wrist()
    hand.step(0.016, x, y, False, False)
    first = hand.wrist() - center
    for _ in range(48):
        hand.step(0.016, x, y, False, False)
    travel = hand.wrist() - center
    assert 0 < first.x() * x < travel.x() * x <= 56
    assert 0 < first.y() * y < travel.y() * y <= 21
    before = hand.wrist()
    hand.step(0.016, x, y, True, False)
    assert hand.wrist().y() > before.y() and hand.left == 1 and hand.right == 0
    hand.step(0.016, x, y, False, True)
    assert 0 < hand.left < 1 and hand.right == 1
    for _ in range(48):
        hand.step(0.016, 0, 0, False, False)
    assert hand.left < 0.01 and hand.right < 0.01 and abs(hand.tilt) < 0.01
    assert hand.wrist().toPoint() == center.toPoint()


def test_only_visible_desk_samples_pointer(pet, monkeypatch):
    calls = []
    monkeypatch.setattr(desk, "pointer", lambda: calls.append(True) or (1, -1, True, True))
    pet.step()
    assert not calls
    pet.set_desk_mode(True)
    pet.step()
    assert calls and pet.motion.left == 1
    pet.pick_up()
    calls.clear()
    pet.step()
    assert not calls
    pet.hide()
    pet.step()
    assert not calls and not pet.animation.isActive() and pet.motion.left == 0
    pet.show()
    pet.set_desk_mode(False)
    pet.step()
    assert not calls


def test_desk_uses_one_face_and_independent_hands(pet):
    pet.set_desk_mode(True)
    pet.animation.stop()
    pet.fold_button.hide()
    pet.choose_size(272)
    pet.frame_time = 0
    still = pet.grab().toImage()
    assert still.hasAlphaChannel() and still.pixelColor(0, 0).alpha() == 0
    assert not still.allGray()
    width, height = still.width(), still.height()
    face = QRect(width // 4, height // 3, width // 2, height // 4)
    left = QRect(0, height * 2 // 3, width // 2, height // 3)
    right = left.translated(width // 2, 0)
    for mood in MOODS:
        pet.mood = mood
        frame = pet.grab().toImage()
        assert frame.copy(face) == still.copy(face)
        if mood != "idle":
            assert frame != still
    pet.mood = "idle"
    pet.motion.step(0.04, -1, 1, True, False)
    mouse = pet.grab().toImage()
    assert mouse.copy(left) != still.copy(left) and mouse.copy(right) == still.copy(right)
    pet.motion = desk.HandMotion()
    pet.motion.step(0.04, 0, 0, False, True)
    keys = pet.grab().toImage()
    assert keys.copy(left) == still.copy(left) and keys.copy(right) != still.copy(right)
