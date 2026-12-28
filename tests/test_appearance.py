from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextLayout
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from astra.meters import QuotaDialog
from astra.notebook import Notebook
from astra.quota import Quotas, Reading


def test_fonts_cover_traditional_chinese_and_latin(app):
    layout = QTextLayout("Astra 78% 隨手記 每週上限 重置券", app.font())
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    families = {run.rawFont().familyName() for run in layout.glyphRuns()}
    assert any(name.startswith("Nunito") for name in families)
    assert families.intersection({"Huninn", "粉圓"})


def test_notebook_and_detail_use_grayscale_text(app, settings, tmp_path):
    quotas = Quotas(settings)
    notes = Notebook(tmp_path / "note.txt", quotas)
    notes.editor.setPlainText("觀星清單 12/30\n帶上熱可可。")
    notes.show()
    meter = notes.meters[0]
    dialog = QuotaDialog("openai", quotas, notes)
    dialog.ensurePolished()
    app.processEvents()
    hint = meter.hint
    hint.set_reading(
        Reading(
            "Codex",
            78,
            "",
            "本機 · 12/28 12:15 更新",
            rows=(("每週上限", 78, 0),),
            points="125.672345",
            resets=3,
        )
    )
    hint.resize(hint.sizeHint())
    for widget in (notes.findChild(QLabel, "name"), notes.editor, meter, dialog.mode, hint):
        font = widget.font()
        assert font.styleStrategy() & QFont.NoSubpixelAntialias
        assert font.hintingPreference() == QFont.PreferNoHinting
    assert notes.grab().toImage().allGray()
    assert hint.grab().toImage().allGray()
    assert "125.672345" in hint.text()
    notes.close()
    quotas.shutdown()


def test_fold_chevron_centred_and_clickable(pet, app):
    button = pet.fold_button
    button.show()
    app.processEvents()
    image = button.grab().toImage()
    assert image.allGray()
    # Measure the dark arrow separately from the lighter circular border.
    ink = [
        (x, y)
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha() > 200 and image.pixelColor(x, y).red() < 140
    ]
    assert ink
    for axis, size in enumerate((image.width(), image.height())):
        values = [point[axis] for point in ink]
        assert abs((min(values) + max(values) + 1 - size) / 2) <= 1
    calls = []
    pet.fold.connect(lambda: calls.append(True))
    QTest.mouseClick(button, Qt.LeftButton)
    assert calls == [True]
