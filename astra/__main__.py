import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import browser
from .appearance import configure_fonts
from .common import ASSETS
from .desktop import Desktop


def smoke(app, desktop):
    """Check the actual GUI executable, deliberately isolated from the user's notes."""
    ok = False
    try:
        desktop.pet.react()
        app.processEvents()
        desktop.show_notes()
        desktop.notes.editor.insertPlainText("Astra 測試")
        app.processEvents()
        grayscale = desktop.notes.grab().toImage().allGray()
        desktop.collapse()
        app.processEvents()
        ok = (
            grayscale
            and desktop.dock.isVisible()
            and all(m.logo.isValid() for m in desktop.dock.meters)
            and desktop.notes.path.read_text(encoding="utf-8") == "Astra 測試"
            and Path(__file__).with_name("gemini.mjs").exists()
        )
        desktop.restore()
        ok = ok and desktop.pet.isVisible()
    finally:
        app.exit(0 if ok else 1)


def run(app, data, testing=False):
    settings = QSettings(str(data / "settings.ini"), QSettings.IniFormat)
    desktop = Desktop(settings, data)
    if testing:
        QTimer.singleShot(100, lambda: smoke(app, desktop))
    return app.exec()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Astra")
    app.setOrganizationName("GPT-DESKPET")
    app.setWindowIcon(QIcon(str(ASSETS / "astra" / "idle.png")))
    fonts_ready = configure_fonts(app)
    if "--smoke-test" in sys.argv:
        if not fonts_ready:
            return 1
        with TemporaryDirectory() as folder:
            return run(app, Path(folder), testing=True)
    data = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    data.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data / "astra.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, "Astra", "Astra 已經在桌面上囉。")
        return 1
    if getattr(sys, "frozen", False) and browser.registered(data):
        # Keep the previously enabled host pointed at the current portable installation.
        try:
            browser.install(data)
        except OSError:
            QMessageBox.warning(app.activeWindow(), "Chrome", "無法更新 Chrome 連線，請確認解壓縮完整。")
    return run(app, data)


if __name__ == "__main__":
    sys.exit(main())
