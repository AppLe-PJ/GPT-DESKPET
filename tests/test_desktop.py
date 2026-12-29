from time import time

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtTest import QTest

from astra import browser
from astra.desktop import Desktop
from astra.meters import QuotaDialog
from astra.notebook import Notebook
from astra.quota import Quotas
from astra.work import Status
from astra.work_ui import WorkDialog


def update(quotas, product, value, reset=0):
    row = {"kind": "weekly", "remaining": value, "reset": reset}
    browser.store({"product": product, "rows": [row]}, quotas.folder)
    quotas.tick()


@pytest.fixture
def desktop(app, settings, tmp_path):
    desk = Desktop(settings, tmp_path)
    app.processEvents()
    yield desk
    desk.notes.work.stop()
    desk.notes.close()
    desk.pet.close()
    desk.dock.close()
    desk.quotas.timer.stop()


def test_open_capture_and_reopen(desktop, app, tmp_path):
    desk = desktop
    QTest.mouseDClick(desk.pet, Qt.LeftButton)
    assert desk.notes.isVisible()
    text = "白龍娘的日常\n筆記測試 ⭐"
    desk.notes.editor.insertPlainText(text)
    QTest.qWait(450)
    assert (tmp_path / "note.txt").read_text(encoding="utf-8") == text
    desk.notes.copy.click()
    assert app.clipboard().text() == text
    desk.notes.editor.insertPlainText("！")
    desk.notes.close()
    reopened = Notebook(tmp_path / "note.txt", desk.quotas)
    assert reopened.editor.toPlainText() == text + "！"
    reopened.close()


def test_fold_to_right_and_restore(desktop, app):
    desk = desktop
    update(desk.quotas, "codex", 43)
    desk.show_notes()
    desk.notes.fold.emit()
    assert desk.dock.isVisible() and not desk.notes.isVisible() and not desk.pet.isVisible()
    assert desk.dock.geometry().right() == app.primaryScreen().availableGeometry().right() - 1
    meter = desk.dock.meters[0]
    assert meter.compact
    assert not meter.hint.isVisible()
    meter.show_hint()
    assert "43%" in meter.hint.text() and meter.hint.isVisible()
    app.sendEvent(meter, QEvent(QEvent.Leave))
    assert not meter.hint.isVisible()
    QTest.mouseClick(meter, Qt.LeftButton)
    assert not desk.dock.isVisible() and desk.pet.isVisible()
    assert not desk.settings.value("collapsed", type=bool)


def test_compact_capsule_and_hint_are_rounded_and_monochrome(desktop, app):
    update(desktop.quotas, "codex", 5)
    update(desktop.quotas, "gemini", 82)
    desktop.collapse()
    meter = desktop.dock.meters[1]
    meter.show_hint()
    app.processEvents()
    assert not desktop.dock.geometry().intersects(meter.hint.geometry())
    for window in (desktop.dock, meter.hint):
        image = window.grab().toImage()
        assert image.pixelColor(0, 0).alpha() == 0
        assert image.pixelColor(image.width() // 2, image.height() // 2).alpha() == 255
        assert image.allGray()
    desktop.restore()
    assert not meter.hint.isVisible()


def test_quota_dialog_zero_unknown_and_expiry(desktop, settings):
    desk = desktop
    assert desk.quotas.read("gemini").remaining is None
    update(desk.quotas, "gemini", 0)
    assert Quotas(settings).read("gemini").remaining == 0
    assert desk.dock.meters[1].reading.remaining == 0
    assert desk.notes.meters[1].reading.remaining == 0
    update(desk.quotas, "gemini", 30, int(time()) - 1)
    assert desk.quotas.read("gemini").remaining is None
    with pytest.raises(ValueError):
        update(desk.quotas, "chatgpt", 101)


@pytest.mark.parametrize("key", ["openai", "gemini"])
@pytest.mark.parametrize("registered", [True, False])
def test_quota_dialog_fits_wrapped_help_in_both_modes(desktop, app, key, registered, monkeypatch):
    monkeypatch.setattr(browser, "registered", lambda folder: registered)
    form = QuotaDialog(key, desktop.quotas, desktop.notes)
    form.show()
    for mode in (0, 1, 0):
        form.mode.setCurrentIndex(mode)
        app.processEvents()
        assert form.hint.height() >= form.hint.heightForWidth(form.hint.width())
        assert form.copy.isVisible() == (mode == 0 and registered)
        assert form.submit.geometry().bottom() < form.height()
    form.close()


def test_corrupt_note_survives(tmp_path, settings, app):
    path = tmp_path / "unreadable"
    path.write_bytes(b"\xff\xfe")
    notebook = Notebook(path, Quotas(settings))
    assert notebook.editor.isReadOnly()
    notebook.close()
    assert path.read_bytes() == b"\xff\xfe"


def test_restart_while_docked(app, settings, tmp_path):
    first = Desktop(settings, tmp_path)
    first.collapse()
    assert first.transition.isVisible()
    QTest.qWait(330)
    assert not first.transition.isVisible()
    original = first.dock.pos()
    first.dock.move(original - QPoint(100, 50))
    first.save()
    first.dock.close()
    second = Desktop(settings, tmp_path)
    assert second.dock.isVisible() and not second.pet.isVisible()
    assert second.dock.pos() == original
    second.dock.meters[1].click()
    assert second.pet.isVisible()
    second.pet.close()
    first.quotas.shutdown()
    second.quotas.shutdown()


def test_work_preview_and_gestures(desktop, app):
    desk = desktop
    desk.show_notes()
    row = desk.notes.work
    assert row.feed is None and not row.timer.isActive()
    row.preview()
    assert desk.pet.mood == "curious" and row.feed is None
    row.tick()
    row.tick()
    assert row.status.test == "failed"
    desk.pet.finish_speech()
    assert desk.pet.mood == "nervous" and desk.pet.speech.isVisible()
    row.action.click()
    assert not desk.pet.speech.isVisible() and not row.timer.isActive()

    QTest.mousePress(desk.pet, Qt.LeftButton)
    desk.pet.pick_up()
    row.preview()
    assert desk.pet.carrying and desk.pet.mood == "nervous"
    QTest.mouseRelease(desk.pet, Qt.LeftButton)
    row.tick()
    assert desk.pet.mood == "surprised"
    desk.collapse()
    row.tick()
    assert not desk.pet.speech.isVisible() and desk.dock.isVisible()
    desk.restore()
    assert desk.pet.mood == "idle"
    row.stop()


def test_work_dialog_and_async_switch(desktop, app, tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "fixture-home"))
    desk = desktop
    row = desk.notes.work
    desk.show_notes()
    for project in (None, tmp_path / ("long-project-" * 8)):
        if project:
            row.observe(project)
        dialog = WorkDialog(row)
        dialog.show()
        app.processEvents()
        assert dialog.hint.height() >= dialog.hint.heightForWidth(dialog.hint.width())
        assert dialog.grab().toImage().allGray()
        dialog.close()

    previous = row.feed
    row.observe(tmp_path / "new")
    row.received(previous, Status("done", "passed", time()))
    for _ in range(100):
        if row.status.task == "missing":
            break
        QTest.qWait(20)
    assert row.name.text() == "new" and row.status.task == "missing"
    assert desk.pet.mood == "idle"
    # Ignore events that were in flight when the user clicked stop.
    previous = row.feed
    row.stop()
    row.received(previous, Status("working", "failed", time()))
    assert row.status == Status() and not row.timer.isActive()
    assert desk.pet.mood == "idle"
    assert "project" not in str(desk.settings.allKeys())


def test_end_of_turn_keeps_failed_test_reaction_and_skips_stale_work(desktop):
    row = desktop.notes.work
    row.present(Status("working", "passed", time() - 120))
    assert desktop.pet.mood == "idle"
    row.present(Status("done", "failed", time()))
    assert desktop.pet.mood == "nervous"
    row.present(Status("done", "failed", time()))
    assert desktop.pet.next_line is None
    desktop.pet.finish_speech()
    row.present(Status("stopped", "", time()))
    assert desktop.pet.mood == "resigned"
    row.stop()


def test_slim_dock_centers_on_the_current_work_area(desktop, app, monkeypatch):
    from PySide6.QtCore import QPoint, QRect

    desk = desktop
    screen = app.primaryScreen().availableGeometry()
    for anchor in (screen.topLeft(), screen.bottomRight()):
        desk.dock.at_edge(anchor)
        app.processEvents()
        assert abs(desk.dock.geometry().center().y() - screen.center().y()) <= 1
        assert desk.dock.geometry().right() == screen.right() - 1
        assert desk.dock.width() < 60 and desk.dock.height() > 116
        first, second = desk.dock.meters
        assert first.geometry().center().x() == second.geometry().center().x()
        assert first.geometry().bottom() + 1 == second.y()
        assert first.width() >= 36 and first.height() >= 46

    # The work area can have a negative origin and an asymmetric taskbar inset.
    monitor = QRect(-1920, -120, 1920, 1040)
    seen = []
    monkeypatch.setattr("astra.meters.screen_rect", lambda point: seen.append(point) or monitor)
    anchor = QPoint(-500, -80)
    desk.dock.at_edge(anchor)
    assert seen == [anchor]
    assert desk.dock.geometry().center().y() == monitor.center().y()
    assert desk.dock.geometry().right() == monitor.right() - 1


def test_gallery_can_browse_every_expression_and_line(desktop, app):
    from astra.behavior import DIZZY, LANDING, LINES, MOODS, WORK_LINES

    notes, pet = desktop.notes, desktop.pet
    QTest.mouseDClick(pet, Qt.LeftButton)
    assert notes.preview_button.isVisible()
    assert notes.preview_button.x() > notes.subtitle.geometry().right()
    assert notes.preview_button.text() == "預覽"
    QTest.mouseClick(notes.preview_button, Qt.LeftButton)
    app.processEvents()
    gallery = notes.gallery
    assert gallery.isVisible() and not notes.editor.isVisible()
    assert set(gallery.buttons) == set(pet.sprites) == set(MOODS)
    assert notes.preview_button.text() == "返回"
    assert notes.preview_button.grab().toImage().allGray()
    expected = {(mood, line) for mood, lines in LINES.items() for line in lines}
    expected.update(("dizzy", line) for line in DIZZY)
    expected.update(("surprised", line) for line in LANDING)
    expected.update(WORK_LINES.values())
    seen = set()
    for mood, button in gallery.buttons.items():
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()
        assert gallery.group.checkedButton() == button
        assert gallery.portrait.icon().cacheKey() == button.icon().cacheKey()
        assert not button.icon().isNull()
        assert gallery.title.text() == MOODS[mood]
        assert gallery.rect().contains(button.geometry())
        if mood == "idle":
            assert not gallery.next.isVisible() and not gallery.previous.isVisible()
            continue
        assert gallery.next.isVisible() and gallery.previous.isVisible()
        first = gallery.line.text()
        for _ in range(len(gallery.lines)):
            line = gallery.line.text()
            assert gallery.line.fontMetrics().horizontalAdvance(line) <= gallery.line.width()
            seen.add((mood, line))
            gallery.next.click()
        assert gallery.line.text() == first
        gallery.previous.click()
        assert gallery.line.text() == gallery.lines[-1]
    assert seen == expected
    assert pet.mood == "idle" and not pet.speech.isVisible()
    assert notes.work.feed is None
    for mood, button in gallery.buttons.items():
        button.click()
        for text in gallery.lines:
            gallery.try_button.click()
            assert pet.mood == mood and pet.speech.text == text
            gallery.next.click()
    assert notes.work.feed is None


def test_gallery_audition_and_journal_state(desktop, app, tmp_path):
    notes, pet = desktop.notes, desktop.pet
    desktop.show_notes()
    notes.editor.insertPlainText("測試草稿")
    cursor = notes.editor.textCursor()
    cursor.setPosition(2)
    notes.editor.setTextCursor(cursor)
    notes.preview_button.click()
    gallery = notes.gallery
    gallery.buttons["dizzy"].click()
    gallery.next.click()
    gallery.try_button.click()
    assert pet.mood == "dizzy" and pet.speech.text == gallery.line.text()
    assert pet.speech.isVisible() and not pet.carrying
    assert pet.last_mood == ""
    gallery.buttons["idle"].click()
    gallery.portrait.click()
    assert not pet.speech.isVisible() and pet.mood == "idle"
    QTest.qWait(450)
    assert (tmp_path / "note.txt").read_text(encoding="utf-8") == "測試草稿"
    QTest.keyClick(notes, Qt.Key_Escape)
    app.processEvents()
    assert notes.isVisible() and notes.editor.isVisible()
    assert notes.editor.textCursor().position() == 2
    assert notes.editor.toPlainText() == "測試草稿"
    notes.preview_button.click()
    desktop.collapse()
    assert not gallery.isVisible() and not notes.isVisible()
    desktop.show_notes()
    assert notes.editor.isVisible() and not gallery.isVisible()


def test_quiet_desk_can_fold_and_restore(desktop, app, settings):
    pet = desktop.pet
    pet.move_to_corner()
    pet.set_desk_mode(True)
    start = pet.geometry()
    desktop.collapse()
    assert desktop.dock.isVisible() and not pet.animation.isActive()
    assert desktop.transition.motion.startValue() == start
    assert desktop.transition.image.width() > desktop.transition.image.height()
    desktop.restore()
    app.processEvents()
    assert not desktop.dock.isVisible() and not desktop.transition.isVisible()
    assert pet.isVisible() and pet.animation.isActive() and pet.geometry() == start
    assert settings.value("deskMode", type=bool) and not settings.contains("pinned")
    QTest.mouseDClick(pet, Qt.LeftButton)
    assert desktop.notes.isVisible()
    desktop.notes.preview_button.click()
    gallery = desktop.notes.gallery
    gallery.buttons["happy"].click()
    gallery.try_button.click()
    assert pet.mood == "idle" and not pet.speech.isVisible() and pet.desk_mode
    assert not gallery.try_button.isEnabled()
    gallery.portrait.click()
    assert not pet.speech.isVisible()
    pet.set_desk_mode(False)
    assert gallery.try_button.isEnabled()
    gallery.try_button.click()
    assert pet.mood == "happy" and pet.speech.isVisible()


def test_typing_while_editing_only_animates_a_visible_desk(desktop):
    pet = desktop.pet
    desktop.show_notes()
    editor = desktop.notes.editor
    QTest.keyClicks(editor, "a")
    assert pet.motion.key == 0
    pet.set_desk_mode(True)
    pet.animation.stop()
    QTest.keyClicks(editor, "b")
    assert pet.motion.key == 1 and editor.toPlainText() == "ab"
    desktop.collapse()
    assert not pet.tracking and pet.motion.key == 0
    QTest.keyClick(desktop.dock, Qt.Key_Shift)
    assert pet.motion.key == 0
    desktop.restore()
    assert pet.tracking
    pet.set_desk_mode(False)
    assert not pet.tracking and pet.motion.key == 0


def test_note_follows_drag_until_title_drag_and_reattaches_on_reopen(desktop, app, monkeypatch):
    from PySide6.QtCore import QRect

    # Allow both windows to fit side by side even at 200% offscreen scaling.
    for module in ("pet", "notebook", "common", "desktop"):
        monkeypatch.setattr(f"astra.{module}.screen_rect", lambda point: QRect(0, 0, 1280, 800))
    pet, notes = desktop.pet, desktop.notes
    pet.move_to_corner()
    desktop.show_notes()
    notes.editor.insertPlainText("暫存原稿")
    initial = notes.pos()
    center = pet.rect().center()
    delta = QPoint(-65, -51)
    QTest.mousePress(pet, Qt.LeftButton, pos=center)
    QTest.mouseMove(pet, center + delta)
    assert pet.carrying and notes.pos() == initial + delta
    QTest.mouseRelease(pet, Qt.LeftButton, pos=center)
    assert notes.editor.textCursor().position() == 4
    assert notes.editor.toPlainText() == "暫存原稿"
    title = QPoint(100, 38)
    QTest.mouseClick(notes, Qt.LeftButton, pos=title)
    assert not notes.detached
    QTest.mousePress(notes, Qt.LeftButton, pos=title)
    QTest.mouseMove(notes, title + QPoint(32, -35))
    QTest.mouseRelease(notes, Qt.LeftButton, pos=title)
    detached = notes.pos()
    assert notes.detached and detached != initial + delta
    pet.move_to_corner()
    pet.set_desk_mode(True)
    desktop.reposition()
    assert notes.pos() == detached
    desktop.show_notes()
    desktop.show_notes()
    assert not notes.detached and notes.pos() == initial
    pet.move(10, 20)
    app.processEvents()
    assert notes.x() > pet.x() and notes.y() == pet.screen().availableGeometry().top()


@pytest.mark.parametrize("index", [0, 1])
def test_drag_either_quota_icon_then_reopen_at_edge(desktop, app, index):
    dock, pet = desktop.dock, desktop.pet
    before = pet.pos()
    desktop.collapse()
    app.processEvents()
    edge = dock.pos()
    meter = dock.meters[index]
    center = meter.rect().center()
    meter.show_hint()
    delta = QPoint(-140, -84)
    QTest.mousePress(meter, Qt.LeftButton, pos=center)
    QTest.mouseMove(meter, center + delta)
    assert dock.pos() == edge + delta and not meter.hint.isVisible()
    QTest.mouseRelease(meter, Qt.LeftButton, pos=center)
    assert dock.isVisible() and not pet.isVisible() and not meter.isDown()
    desktop.reposition()
    assert dock.pos() == edge + delta
    QTest.mouseClick(meter, Qt.LeftButton)
    assert pet.isVisible() and pet.pos() == before
    desktop.collapse()
    assert dock.pos() == edge and not dock.moved
    desktop.restore()


def test_drag_capsule_clamps_on_left_and_hint_opens_on_right(desktop, app):
    desktop.collapse()
    dock = desktop.dock
    app.processEvents()
    center = dock.rect().center()
    QTest.mousePress(dock, Qt.LeftButton, pos=center)
    QTest.mouseMove(dock, QPoint(-1200, 20))
    QTest.mouseRelease(dock, Qt.LeftButton, pos=center)
    assert dock.pos().x() == dock.screen().availableGeometry().left()
    first = dock.meters[0]
    first.show_hint()
    assert first.hint.geometry().left() > dock.geometry().right()
    desktop.restore()


def test_following_note_clamps_and_prefers_space_above_on_narrow_screen(desktop, monkeypatch):
    from PySide6.QtCore import QRect

    note = desktop.notes
    screen = QRect(-640, -50, 640, 780)
    monkeypatch.setattr("astra.notebook.screen_rect", lambda point: screen)
    anchor = QRect(-435, 500, 208, 208)
    note.present(anchor)
    assert screen.contains(note.geometry())
    assert note.geometry().bottom() < anchor.top()
    anchor.moveTopLeft(screen.topLeft())
    note.follow(anchor)
    assert screen.contains(note.geometry()) and note.x() > anchor.x()
    assert note.y() == screen.top()
    assert not note.detached
