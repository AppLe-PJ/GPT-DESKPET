import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from astra.appearance import configure_fonts
from astra.pet import Pet


@pytest.fixture(scope="session")
def app():
    instance = QApplication.instance() or QApplication([])
    configure_fonts(instance)
    instance.setQuitOnLastWindowClosed(False)
    return instance


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "test.ini"), QSettings.IniFormat)


@pytest.fixture
def pet(app, settings):
    window = Pet(settings)
    window.move(200, 200)
    window.show()
    app.processEvents()
    yield window
    window.close()
    window.speech.close()
