"""Keep the visible forms in sync without ever orphaning the hidden pet."""

from PySide6.QtWidgets import QApplication

from .common import clamp, screen_rect
from .meters import Dock
from .notebook import Notebook
from .pet import Pet
from .quota import Quotas
from .transition import FoldTransition


class Desktop:
    def __init__(self, settings, data):
        self.settings = settings
        self.pet = Pet(settings)
        self.transition = FoldTransition()
        self.quotas = Quotas(settings)
        self.notes = Notebook(data / "note.txt", self.quotas)
        self.notes.work.reaction.connect(self.pet.work_reaction)
        self.notes.play.connect(self.pet.preview_reaction)
        self.dock = Dock(self.quotas)
        self.pet.activated.connect(self.show_notes)
        self.pet.placement_changed.connect(self.follow_notes)
        self.pet.mode_changed.connect(self.notes.set_quiet)
        self.notes.set_quiet(self.pet.desk_mode)
        self.pet.fold.connect(self.collapse)
        self.notes.fold.connect(self.collapse)
        self.dock.restored.connect(self.restore)
        self.dock.notes.connect(self.show_notes)
        self.pet.exit_requested.connect(self.quit)
        self.dock.exit_requested.connect(self.quit)
        app = QApplication.instance()
        app.setQuitOnLastWindowClosed(False)
        app.aboutToQuit.connect(self.save)
        app.aboutToQuit.connect(self.notes.work.stop)
        app.aboutToQuit.connect(self.quotas.shutdown)
        app.screenRemoved.connect(self.reposition)
        app.screenAdded.connect(self.screen_added)
        for screen in app.screens():
            screen.availableGeometryChanged.connect(self.reposition)
        if settings.value("collapsed", False, type=bool):
            self.collapse()
        else:
            self.pet.show()

    def screen_added(self, screen):
        screen.availableGeometryChanged.connect(self.reposition)
        self.reposition()

    def follow_notes(self):
        if self.notes.isVisible():
            self.notes.follow(self.pet.geometry())

    def reposition(self):
        self.pet.fit_screen()
        if self.dock.isVisible():
            self.dock.fit_screen(self.pet.geometry().center())
        if self.notes.isVisible() and self.notes.detached:
            area = screen_rect(self.notes.geometry().center())
            self.notes.move(clamp(self.notes.pos(), self.notes.size(), area))
        else:
            self.follow_notes()

    def show_notes(self):
        if self.dock.isVisible():
            self.restore()
        self.pet.relax()
        if self.notes.isVisible():
            self.notes.close()
        else:
            self.quotas.viewed("openai")
            self.notes.present(self.pet.geometry())

    def collapse(self):
        if not self.notes.close():
            return
        self.dock.at_edge(self.pet.geometry().center())
        if self.pet.isVisible():
            self.transition.shrink(self.pet, self.dock)
        self.pet.hide()
        self.settings.setValue("collapsed", True)
        self.pet.save_position()

    def restore(self):
        self.transition.cancel()
        self.dock.hide()
        self.pet.show()
        self.settings.setValue("collapsed", False)
        self.settings.sync()

    def save(self):
        self.pet.save_position()
        self.notes.flush()

    def quit(self):
        if self.notes.flush():
            QApplication.quit()
        else:
            self.notes.present(self.pet.geometry())
