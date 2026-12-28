from time import time

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest

from astra import browser
from astra.desktop import Desktop
from astra.meters import QuotaDialog
from astra.notebook import Notebook
from astra.quota import Quotas


def update(quotas, product, value, reset=0):
    row = {"kind": "weekly", "remaining": value, "reset": reset}
    browser.store({"product": product, "rows": [row]}, quotas.folder)
    quotas.tick()


@pytest.fixture
def desktop(app, settings, tmp_path):
    desk = Desktop(settings, tmp_path)
    app.processEvents()
    yield desk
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
    first.dock.close()
    second = Desktop(settings, tmp_path)
    assert second.dock.isVisible() and not second.pet.isVisible()
    second.dock.meters[1].click()
    assert second.pet.isVisible()
    second.pet.close()
    first.quotas.shutdown()
    second.quotas.shutdown()
