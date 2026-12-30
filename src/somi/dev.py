"""Opt-in terminal diagnostics, separate from structured logging."""

from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event

_active: ContextVar[Event | None] = ContextVar("dev_session", default=None)


def single_line(text):
    printable = "".join(ch if ch.isprintable() else " " for ch in text)
    return " ".join(printable.split())


def show(label, value):
    stop = _active.get()
    if stop is not None and not stop.is_set():
        try:
            print(f"{label}: {single_line(str(value))}", flush=True)
        except (OSError, ValueError):
            # A closed terminal or unsupported character must not break speech.
            pass


@contextmanager
def session(enabled):
    stop = Event() if enabled else None
    token = _active.set(stop)
    try:
        show("Developer mode", "Transcripts and replies are visible in this terminal.")
        yield
    finally:
        if stop is not None:
            stop.set()
        _active.reset(token)


def reader(target, cancelled):
    """Pass only the display opt-in to the reader and silence stale turns."""
    if _active.get() is None:
        return target

    def run():
        token = _active.set(cancelled)
        try:
            target()
        finally:
            _active.reset(token)

    return run
