"""The core owns state; local clients submit commands and read snapshots."""

from collections import deque
from threading import Condition
from uuid import uuid4


COMMANDS = ("status", "watch", "pause", "resume", "mute", "unmute", "quit")
_ACTIONS = (set(COMMANDS) - {"watch"}) | {"activate"}


class TurnCancelled(Exception):
    """Unwind the current turn and release any open audio streams."""


class SpeechMuted(Exception):
    """Abort output while allowing conversation and scheduling to continue."""


class Lifecycle:
    def __init__(self):
        self._changed = Condition()
        self._instance = uuid4().hex
        self._phase = "starting"
        self._paused = False
        self._muted = False
        self._cancelled = False
        self._stopping = False
        self._activation = 0
        self._revision = 0
        self._events = deque([self._snapshot()], maxlen=24)

    def _snapshot(self):
        return {
            "instance": self._instance,
            "revision": self._revision,
            "phase": self._phase,
            "pause_requested": self._paused,
            "muted": self._muted,
            "activation": self._activation,
        }

    def _publish(self):
        self._revision += 1
        self._events.append(self._snapshot())
        self._changed.notify_all()

    @property
    def muted(self):
        with self._changed:
            return self._muted

    @property
    def stopping(self):
        with self._changed:
            return self._stopping

    def phase(self, phase):
        with self._changed:
            if not self._stopping and phase != self._phase:
                self._phase = phase
                self._publish()

    def begin(self):
        """Acknowledge pause once the foreground has unwound the old turn."""
        with self._changed:
            if self._stopping:
                raise TurnCancelled
            self._cancelled = False
            if self._paused:
                self.phase("paused")
            return not self._paused

    def check(self):
        with self._changed:
            if self._cancelled or self._stopping:
                raise TurnCancelled

    def check_output(self):
        with self._changed:
            self.check()
            if self._muted:
                raise SpeechMuted

    def wait(self, seconds):
        with self._changed:
            if not self._stopping:
                self._changed.wait(seconds)

    def stop(self):
        with self._changed:
            if not self._stopping:
                self._stopping = True
                self._phase = "stopping"
                self._publish()

    def request(self, message):
        if not isinstance(message, dict) or not isinstance(message.get("op"), str):
            raise ValueError("Invalid local command.")
        op = message["op"]
        with self._changed:
            if op == "events":
                return self._read_events(message)
            if op not in _ACTIONS or message.keys() != {"op"}:
                raise ValueError("Invalid local command.")
            if not self._stopping:
                if op == "activate":
                    self._activation += 1
                    self._publish()
                elif op == "quit":
                    self.stop()
                elif op == "pause" and not self._paused:
                    self._paused = self._cancelled = True
                    self._publish()
                elif op == "resume" and self._paused:
                    self._paused = False
                    self._publish()
                elif op in ("mute", "unmute") and self._muted != (op == "mute"):
                    self._muted = op == "mute"
                    self._publish()
            return {"state": self._snapshot()}

    def _read_events(self, message):
        if message.keys() != {"op", "instance", "after"}:
            raise ValueError("Invalid event cursor.")
        instance, after = message["instance"], message["after"]
        if not isinstance(instance, str) or type(after) is not int:
            raise ValueError("Invalid event cursor.")
        oldest_cursor = self._events[0]["revision"] - 1
        reset = instance != self._instance or not oldest_cursor <= after <= self._revision
        events = [] if reset else [dict(event) for event in self._events if event["revision"] > after]
        return {"state": self._snapshot(), "events": events, "reset": reset}
