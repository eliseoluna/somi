"""Single foreground owner for local voice commands and due announcements."""

from pathlib import Path
import sqlite3
from threading import Event
from time import time

from .commands import Commands
from . import desktop
from .store import Schedule


class AlertDue(Exception):
    """Leave wake detection and release the microphone before speaking."""


class Reminders:
    def __init__(self, path: Path, clock=time):
        self.schedule = Schedule(path)
        self.commands = Commands(self.schedule)
        self.clock = clock
        self.next_due = 0
        self._schedule_changed = Event()

    def refresh(self):
        # A failed read retries later without spinning or blocking conversation.
        self.next_due = self.clock() + 30
        due = self.schedule.next_due()
        self.next_due = due if due is not None else float("inf")

    def check(self):
        # Called once per wake frame. Only touch SQLite on a deadline.
        if self._schedule_changed.is_set() or self.clock() >= self.next_due:
            raise AlertDue

    def desktop_request(self, message):
        op = message["op"]
        try:
            if op == "reminder-list":
                return desktop.view(self.schedule, message)
            mutation = desktop.add if op == "reminder-add" else desktop.cancel
            changed, status = mutation(self.schedule, message, self.clock())
        except (OSError, sqlite3.Error):
            return {"message": "Couldn’t access the local schedule."}
        except (ValueError, OverflowError):
            return {"message": "Check the item and its time, then try again."}
        if changed:
            self._schedule_changed.set()
        return {"changed": changed, "message": status}

    def handle(self, text):
        try:
            reply = self.commands.handle(text, self.clock())
            if reply:
                self.next_due = 0
            return reply
        except (OSError, sqlite3.Error):
            self.next_due = 0
            return "I couldn't access your local schedule. Please check your reminders."

    def pending_audio(self, announce):
        """Deliver serially, and acknowledge each alert only after playback."""
        if self._schedule_changed.is_set():
            self._schedule_changed.clear()
            self.next_due = 0
        if self.clock() < self.next_due:
            return
        self.next_due = self.clock() + 30
        if not self.schedule.path.exists():
            self.next_due = float("inf")
            return
        while True:
            now = self.clock()
            alert = self.schedule.claim(now)
            if alert is None:
                self.refresh()
                return
            self.commands.pending = None
            late = now - alert.due > 60
            if alert.kind == "timer":
                message = f"Your timer for {alert.label} went off." if late else f"Your timer for {alert.label} is up."
            else:
                message = ("Missed reminder. " if late else "Reminder. ") + alert.label + "."
            if not announce(message):
                return
            self.schedule.delivered(alert, self.clock())
