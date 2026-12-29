import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import browser, desk
from .appearance import configure_fonts
from .common import ASSETS
from .desktop import Desktop


def smoke(app, desktop):
    """Check the actual GUI executable, deliberately isolated from the user's notes."""
    code = 1
    try:
        desktop.pet.react()
        app.processEvents()
        desktop.show_notes()
        desktop.notes.editor.insertPlainText("Astra 測試")
        app.processEvents()
        desktop.notes.work.preview()
        app.processEvents()
        work_ok = desktop.pet.mood == "curious" and desktop.notes.work.feed is None
        grayscale = desktop.notes.grab().toImage().allGray()
        desktop.notes.work.stop()
        desktop.notes.preview_button.click()
        gallery = desktop.notes.gallery
        gallery.buttons["dizzy"].click()
        gallery.next.click()
        gallery.try_button.click()
        app.processEvents()
        gallery_ok = (
            gallery.isVisible()
            and desktop.pet.mood == "dizzy"
            and desktop.pet.speech.text == gallery.line.text()
            and all(not button.icon().isNull() for button in gallery.buttons.values())
        )
        desktop.collapse()
        app.processEvents()
        work_area = desktop.dock.screen().availableGeometry()
        ok = (
            work_ok
            and gallery_ok
            and desktop.dock.isVisible()
            and abs(desktop.dock.geometry().center().y() - work_area.center().y()) <= 1
            and all(m.logo.isValid() for m in desktop.dock.meters)
            and desktop.notes.path.read_text(encoding="utf-8") == "Astra 測試"
            and Path(__file__).with_name("gemini.mjs").exists()
        )
        desktop.restore()
        pet = desktop.pet
        pet.set_desk_mode(True)
        pet.move_to_corner()
        app.processEvents()
        pet.step()
        pet.work_reaction(("happy", "測試"))
        pet.react()
        still = pet.grab().toImage()
        pet.motion.type_tap()
        frame = pet.grab().toImage()
        corner = pet.screen().availableGeometry().bottomRight()
        desk_ok = (
            desk.atlas().hasAlphaChannel()
            and (app.platformName() != "windows" or pet.native_typing)
            and frame != still
            and not pet.speech.isVisible()
            and pet.mood == "idle"
            and not frame.isNull()
            and not frame.allGray()
            and pet.height() < pet.width()
            and (pet.geometry().bottomRight() - corner).manhattanLength() <= 2
        )
        if ok and pet.isVisible() and desk_ok:
            code = 0 if grayscale else 3
    finally:
        app.exit(code)


def run(app, data, testing=False):
    settings = QSettings(str(data / "settings.ini"), QSettings.IniFormat)
    desktop = Desktop(settings, data)
    if testing:
        QTimer.singleShot(100, lambda: smoke(app, desktop))
    return app.exec()


def main():
    if sys.platform == "win32":
        # Qt's native Windows rasterizer can still use ClearType on translucent windows.
        # FreeType honors NoSubpixelAntialias for the app without changing system settings.
        os.environ.setdefault("QT_QPA_PLATFORM", "windows:fontengine=freetype")
    app = QApplication(sys.argv)
    app.setApplicationName("Astra")
    app.setOrganizationName("GPT-DESKPET")
    app.setWindowIcon(QIcon(str(ASSETS / "astra" / "idle.png")))
    fonts_ready = configure_fonts(app)
    if "--smoke-test" in sys.argv:
        if not fonts_ready:
            return 2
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
