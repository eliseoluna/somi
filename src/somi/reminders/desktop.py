"""Bounded local desktop operations on the core's existing reminder schedule."""

from datetime import datetime
from math import isfinite

from .commands import reminder_time, valid_label
from .duration import format_duration, parse_duration

PAGE_SIZE = 3
OPS = ("reminder-list", "reminder-add", "reminder-cancel")


def view(schedule, message):
    offset = message.get("offset")
    if message.keys() != {"op", "offset"} or type(offset) is not int or not 0 <= offset <= 100_000:
        raise ValueError("Invalid reminder page.")
    rows = schedule.upcoming(limit=PAGE_SIZE + 1, offset=offset * PAGE_SIZE)
    return {
        "rows": [{"id": str(item.id), "due": item.due, "title": item.label,
                  "timing": _timing(item)} for item in rows[:PAGE_SIZE]],
        "hasMore": len(rows) > PAGE_SIZE,
    }


def _timing(item):
    due = datetime.fromtimestamp(item.due).strftime("%a, %b %d · %I:%M %p")
    repeat = {1: " · daily", 7: " · weekly"}.get(item.repeat, "")
    return f"{item.kind.capitalize()} · {due}{repeat}"


def add(schedule, message, now):
    if message.keys() != {"op", "kind", "label", "when"}:
        raise ValueError("Invalid reminder request.")
    kind, label, when = (message[key] for key in ("kind", "label", "when"))
    if kind not in ("timer", "reminder") or not isinstance(when, str) or not isinstance(label, str):
        raise ValueError("Invalid reminder request.")
    label, when = label.strip(), when.strip()
    if not 1 <= len(when) <= 120:
        raise ValueError("Invalid reminder time.")
    if kind == "timer":
        duration = parse_duration(when)
        due, repeat = now + duration, 0
        label = label or format_duration(duration)
    else:
        due, repeat, _ = reminder_time(when, now)
    if not valid_label(label):
        raise ValueError("Invalid reminder label.")
    saved = schedule.add(kind, label, due, repeat)
    return saved, "Timer added." if saved and kind == "timer" else (
        "Reminder added." if saved else "That item is already pending.")


def cancel(schedule, message, now):
    if message.keys() != {"op", "id", "due"}:
        raise ValueError("Invalid cancellation request.")
    item_id, due = message["id"], message["due"]
    if (not isinstance(item_id, str) or not 1 <= len(item_id) <= 19
            or not item_id.isascii() or not item_id.isdecimal()
            or not 0 < int(item_id) < 2**63
            or type(due) not in (int, float) or not 0 < due < 253402300800 or not isfinite(due)):
        raise ValueError("Invalid cancellation request.")
    cancelled = schedule.cancel_pending(int(item_id), due, now)
    return cancelled, "Cancelled." if cancelled else "That item changed or is being delivered."
