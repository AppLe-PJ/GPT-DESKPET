import sys

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox
from pathlib import Path

from .common import ASSETS
from .pet import Pet


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Astra")
    app.setOrganizationName("GPT-DESKPET")
    app.setWindowIcon(QIcon(str(ASSETS / "astra" / "idle.png")))
    font = QFont()
    font.setFamilies(["Microsoft JhengHei UI", "Noto Sans CJK TC", "PingFang TC", "sans-serif"])
    font.setPixelSize(14)
    app.setFont(font)
    data = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    data.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data / "astra.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, "Astra", "Astra 已經在桌面上囉。")
        return 1
    settings = QSettings(str(data / "settings.ini"), QSettings.IniFormat)
    pet = Pet(settings)
    pet.activated.connect(pet.react)
    app.aboutToQuit.connect(pet.save_position)
    pet.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
