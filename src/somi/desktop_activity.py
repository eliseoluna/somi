"""Local data shown on the circular desktop activity pages."""

import sqlite3
from time import time
import tomllib

from PySide6.QtCore import QObject, Property, Signal, Slot

from somi import settings
from somi.archive import Archive
from somi.facts import select_facts


def read_memory():
    directory = settings.config_dir()
    messages = []
    rows = []
    facts = []
    try:
        days = int(settings.get("history", "retention_days"))
        rows = Archive(directory / "history.sqlite3", days).preview(20, int(time()))
    except (OSError, ValueError, TypeError, sqlite3.Error):
        messages.append("Couldn’t read saved conversations.")
    try:
        with (directory / "facts.toml").open("rb") as file:
            stored = tomllib.load(file)
        for key in stored:
            try:
                value = select_facts(stored, [key])[key]
            except ValueError:
                continue
            facts.append({"name": key, "value": value})
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        messages.append("Couldn’t read facts.toml.")
    return {
        "savedTurns": [{"question": question, "answer": answer} for question, answer in rows],
        "facts": facts,
        "memoryMessage": " ".join(messages),
    }


class DesktopActivity(QObject):
    changed = Signal()
    requested = Signal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._visible = False
        self._section = "conversation"
        self._developer = False
        self._revision = 0
        self._data = {}

    section = Property(str, lambda self: self._section, notify=changed)
    conversation = Property("QVariantList", lambda self: self._data.get("conversation", []), notify=changed)
    savedTurns = Property("QVariantList", lambda self: self._data.get("savedTurns", []), notify=changed)
    facts = Property("QVariantList", lambda self: self._data.get("facts", []), notify=changed)
    diagnostics = Property("QVariantList", lambda self: self._data.get("diagnostics", []), notify=changed)
    developerEnabled = Property(bool, lambda self: self._developer, notify=changed)
    conversationMessage = Property(str, lambda self: self._data.get("conversationMessage", ""), notify=changed)
    memoryMessage = Property(str, lambda self: self._data.get("memoryMessage", ""), notify=changed)
    developerMessage = Property(str, lambda self: self._data.get("developerMessage", ""), notify=changed)

    @Slot(bool)
    def setVisible(self, visible):
        if self._visible != visible:
            self._visible = visible
            if not visible:
                self._developer = False
            self._request()

    @Slot(str)
    def selectSection(self, section):
        if section in ("conversation", "memory", "developer") and section != self._section:
            self._section = section
            self._developer = False
            self._request()

    @Slot(bool)
    def setDeveloperEnabled(self, enabled):
        if self._visible and self._section == "developer" and self._developer != enabled:
            self._developer = enabled
            self._request()

    @Slot()
    def refresh(self):
        if self._visible and self._section == "memory":
            self._request()

    def _request(self):
        self._revision += 1
        self._data = {}
        mode = self._section if self._visible else ""
        if mode == "developer" and not self._developer:
            mode = ""
        self.requested.emit(self._revision, mode)
        self.changed.emit()

    @Slot(int, object)
    def update(self, revision, data):
        if revision == self._revision and self._visible and data != self._data:
            self._data = data
            self.changed.emit()
