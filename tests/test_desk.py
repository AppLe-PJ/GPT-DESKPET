from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from astra import desk
from astra.pet import Pet


def action(menu, label):
    return next(a for a in menu.actions() if a.text() == label)


def test_move_to_corner_once_and_restart_from_menu(pet, settings, app):
    pet.move(42, 51)
    corner = pet.screen().availableGeometry().bottomRight()
    assert not action(pet.menu, "半身模式").isChecked()
    move = action(pet.menu, "移動到右下角")
    assert not move.isCheckable()
    move.trigger()
    assert pet.geometry().bottomRight() == corner
    action(pet.menu, "半身模式").trigger()
    for size in pet.SIZES:
        selected = next(a for a in pet.sizes.actions() if a.data() == size)
        selected.trigger()
        assert selected.isChecked()
        assert pet.height() < pet.width() == size
        assert pet.geometry().bottomRight() == corner
    start = pet.pos()
    center = pet.rect().center()
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    QTest.mouseMove(pet, center - QPoint(36, 22))
    assert pet.carrying
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center)
    free = pet.pos()
    assert free == start - QPoint(36, 22)
    assert pet.mood == "idle" and not pet.speech.isVisible() and pet.tracking
    pet.close()

    other = Pet(settings)
    other.show()
    app.processEvents()
    assert other.pos() == free and other.width() == pet.width()
    assert action(other.menu, "半身模式").isChecked()
    assert not other.talk_action.isVisible()
    action(other.menu, "半身模式").trigger()
    assert other.width() == other.height() and other.talk_action.isVisible()
    assert not settings.contains("pinned") and not settings.value("deskMode", type=bool)
    other.close()


def test_old_pin_becomes_a_free_position_on_first_start(app, settings):
    settings.setValue("pinned", True)
    settings.setValue("pinScreen", "disconnected")
    pet = Pet(settings)
    pet.show()
    assert pet.geometry().bottomRight() == pet.screen().availableGeometry().bottomRight()
    assert not settings.contains("pinScreen") and not settings.contains("pinned")
    pet.move(45, 65)
    pet.fit_screen()
    assert pet.pos() == QPoint(45, 65)
    pet.close()


def test_corner_on_negative_monitor_does_not_follow_later_changes(pet, monkeypatch):
    area = QRect(-1920, -220, 1920, 1025)
    monkeypatch.setattr("astra.pet.screen_rect", lambda point: area)
    pet.move_to_corner()
    assert pet.geometry().bottomRight() == area.bottomRight()
    start = pet.pos()
    area.adjust(0, 0, 90, 48)
    pet.fit_screen()
    assert pet.pos() == start


@pytest.mark.parametrize("half", [True, False])
def test_drag_has_no_swing_or_rescaling(pet, half):
    pet.set_desk_mode(half)
    pet.move_to_corner()
    pet.animation.stop()
    center = pet.rect().center()
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    pet.pick_up()
    still = pet.grab().toImage()
    for _ in range(3):
        QTest.mouseMove(pet, center - QPoint(25, 17))
        pet.frame_time -= 0.04
        pet.step()
        assert pet.grab().toImage() == still
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center)
    assert pet.mood == ("idle" if half else "surprised")


def test_quiet_mode_cancels_pending_click_and_all_reactions(pet):
    pet.react()
    assert pet.speech.isVisible()
    QTest.mouseClick(pet, Qt.LeftButton)
    assert pet.click.isActive()
    pet.set_desk_mode(True)
    assert not pet.click.isActive() and not pet.speech.isVisible()
    QTest.mouseClick(pet, Qt.LeftButton)
    assert not pet.click.isActive() and not pet.talk_action.isVisible()
    pet.react()
    pet.work_reaction(("surprised", "工作測試"))
    pet.preview_reaction("happy", "預覽測試")
    assert pet.mood == "idle" and not pet.speech.isVisible()
    assert not pet.rest.isActive() and not pet.work_speaking and not pet.next_line
    activated = []
    pet.activated.connect(lambda: activated.append(True))
    QTest.mouseDClick(pet, Qt.LeftButton)
    assert activated == [True]
    pet.set_desk_mode(False)
    pet.react()
    assert pet.speech.isVisible() and pet.talk_action.isVisible()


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
    left = QRect(0, height * 2 // 3, width // 2, height // 3)
    right = left.translated(width // 2, 0)
    pet.motion.step(0.04, -1, 1, True, False)
    mouse = pet.grab().toImage()
    assert mouse.copy(left) != still.copy(left) and mouse.copy(right) == still.copy(right)
    pet.motion = desk.HandMotion()
    pet.motion.step(0.04, 0, 0, False, True)
    right_click = pet.grab().toImage()
    assert right_click.copy(left) != still.copy(left) and right_click.copy(right) == still.copy(right)
    pet.motion = desk.HandMotion()
    pet.motion.type_tap()
    keys = pet.grab().toImage()
    assert keys.copy(left) == still.copy(left) and keys.copy(right) != still.copy(right)
    for _ in range(12):
        pet.motion.step(0.016, 0, 0, False, False)
    assert pet.grab().toImage() == still


def test_activity_is_only_a_notification_and_never_requests_keyboard_data(pet, monkeypatch):
    import ctypes
    from ctypes.wintypes import MSG

    calls = []

    def register(device, count, size):
        data = device._obj
        assert count == 1 and size == ctypes.sizeof(data)
        calls.append((data.usage_page, data.usage, data.flags, data.target))
        return True

    api = SimpleNamespace(RegisterRawInputDevices=register)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(user32=api), raising=False)
    assert desk.register_keyboard(139)
    monkeypatch.setattr(pet, "native_typing", True)
    msg = MSG()
    msg.message = 0x0200  # mouse move
    assert pet.nativeEvent(b"windows_generic_MSG", ctypes.addressof(msg)) == (False, 0)
    assert pet.motion.key == 0
    msg.message = 0x00FF  # keyboard activity, no input payload
    assert pet.nativeEvent(b"windows_generic_MSG", ctypes.addressof(msg)) == (False, 0)
    assert pet.motion.key == 1
    assert desk.register_keyboard(None)
    assert calls == [(1, 6, 0x100, 139), (1, 6, 1, None)]


def test_typing_bursts_have_a_visible_release():
    hand = desk.HandMotion()
    hand.type_tap()
    assert hand.key == 1
    for _ in range(4):
        hand.step(0.02, 0, 0, False, False)
        hand.type_tap()
    assert 0 < hand.key < 0.5
    for _ in range(4):
        hand.step(0.02, 0, 0, False, False)
    assert hand.key == 0
    hand.type_tap()
    assert hand.key == 1
