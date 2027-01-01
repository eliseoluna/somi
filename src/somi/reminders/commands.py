"""Local voice commands. Model output never reaches these write operations."""

from datetime import datetime
from math import ceil
import re

from .duration import format_duration, parse_duration, parse_number
from .walltime import parse_when

_TIMER = re.compile(r"(?:(?:set|start|create|put on) (?:me )?(?:a |an )?)?(?:timer for (.+)|(.+?) timer)", re.I)
_LIST = re.compile(r"(?:list|show|read|what are) (?:all )?(?:my )?(?:active |upcoming )?(timers|reminders)", re.I)
_CANCEL = re.compile(r"(?:cancel|delete|remove|stop) (?:the |my )?(timer|reminder)(?: (?:number )?([a-z -]+|\d{1,9}))?", re.I)
_HELP = "Please say set a timer for five minutes, or remind me tomorrow at nine AM to call Alex."


def reminder_time(text, now):
    if text.lower().startswith("in "):
        seconds = parse_duration(text[3:])
        return now + seconds, 0, "in " + format_duration(seconds)
    wall, repeat = parse_when(text, datetime.fromtimestamp(now))
    due = wall.timestamp()
    if datetime.fromtimestamp(due) != wall or due <= now:
        raise ValueError("Invalid local time.")
    return due, repeat, _time(due, repeat)


def _time(due, repeat):
    local = datetime.fromtimestamp(due)
    day = local.strftime("%A, %B %d")
    if repeat == 1:
        day = "every day"
    if repeat == 7:
        day = "every " + local.strftime("%A")
    return day + " at " + local.strftime("%I:%M %p").lstrip("0")


def _reminder(text, now):
    if text.lower().startswith("to "):
        body = text[3:]
        for match in re.finditer(r" (?:in|at|tomorrow|today|every|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) ", body, re.I):
            try:
                timing = reminder_time(body[match.start() + 1:], now)
            except ValueError:
                if body[match.start() + 1:].lower().startswith(("today at ", "tomorrow at ", "every ")):
                    raise
                continue
            return body[:match.start()], timing
    else:
        when, label = re.split(r" to ", text, maxsplit=1, flags=re.I)
        return label, reminder_time(when, now)
    raise ValueError("Missing time.")


def _describe(item, now):
    if item.kind == "timer":
        remaining = ceil(item.due - now)
        status = format_duration(remaining) + " left" if remaining > 0 else "due now"
        return f"Timer {item.id}, {status}."
    return f"Reminder {item.id}, {_time(item.due, item.repeat)}, {item.label}."


def valid_label(label):
    return 1 <= len(label) <= 160 and label.isprintable() and any(c.isalnum() for c in label)


class Commands:
    def __init__(self, schedule):
        self.schedule = schedule
        self.pending = None
        self.last_kind = None

    def handle(self, text, now):
        text = " ".join(text.split()).rstrip("?.!")
        text = re.sub(r"^(?:please,? |(?:can|could|would|will) you )+|,? please$", "", text, flags=re.I)
        text = re.sub(r"^(?:set|create|add|make) (?:me )?(?:a )?reminder (?:for )?", "remind me ", text, flags=re.I)
        text = re.sub(r"^give me a reminder (?:for )?", "remind me ", text, flags=re.I)
        lower = text.lower().replace("’", "'")
        previous, self.last_kind = self.last_kind, None
        listing_request = re.fullmatch(
            r"(?:do i have any|what|which|what about my|how about my) (?:active |upcoming )?"
            r"(timers|reminders)(?: do i have| are running| are pending)?", lower)
        if listing_request:
            text = "list " + listing_request[1]
        elif previous and lower in ("list them", "read them back", "which ones"):
            text = f"list {previous}s"
        elif previous == "timer" and lower in ("how much longer", "how long is left", "how long left"):
            text = "list timers"
        elif lower in ("how much time's left", "how long is left on my timer",
                       "how much longer on my timer", "how's my timer doing"):
            lower = "how much time is left"
        pending, self.pending = self.pending, None
        if pending and lower in ("yes", "confirm", "yes cancel it", "yes, cancel it", "no", "never mind"):
            item, expires = pending
            if lower in ("no", "never mind") or now > expires:
                return "Nothing was cancelled."
            if self.schedule.cancel(item):
                return f"Cancelled {item.kind} {item.id}."
            return "That item is no longer pending."

        cancel = _CANCEL.fullmatch(text)
        listing = _LIST.fullmatch(text)
        if cancel or listing or lower in ("how much time is left", "how much time is left on my timer"):
            kind = "timer"
            if cancel:
                kind = cancel[1].lower()
            elif listing:
                kind = listing[1].lower()[:-1]
            items = self.schedule.upcoming(kind)
            if cancel and cancel[2]:
                try:
                    item_id = parse_number(cancel[2])
                except ValueError:
                    return "Please say the item number to cancel."
                items = [item for item in items if item.id == item_id]
            if not items:
                return f"No matching {kind} is pending."
            if cancel and len(items) == 1:
                self.pending = items[0], now + 30
                return _describe(items[0], now) + " Cancel it? Say yes or no."
            self.last_kind = kind
            prefix = "Which one? Say cancel and its type and number. " if cancel else ""
            return prefix + " ".join(_describe(item, now) for item in items)

        timer = _TIMER.fullmatch(text)
        if timer and not re.match(r"^(?:set|start|create|put on|timer for)\b", lower):
            # Only a bare duration is a command. Leave questions about timers alone.
            if not re.search(r"\b(?:seconds?|minutes?|hours?|days?) timer$", lower):
                return None
        try:
            if timer:
                seconds = parse_duration(re.sub(r"(?<=\w)-(?=seconds?|minutes?|hours?|days?)", " ",
                                                timer[1] or timer[2], flags=re.I))
                duration = format_duration(seconds)
                saved = self.schedule.add("timer", duration, now + seconds)
                self.last_kind = "timer"
                return f"Timer set for {duration}." if saved else "That timer is already set."
            if lower.startswith("remind me "):
                label, (due, repeat, timing) = _reminder(text[10:], now)
                label = label.strip(" ,")
                if not valid_label(label):
                    raise ValueError
                saved = self.schedule.add("reminder", label, due, repeat)
                self.last_kind = "reminder"
                if saved:
                    return f"I'll remind you {timing} to {label}."
                return "That reminder is already set."
        except (ValueError, OverflowError):
            return _HELP
        if re.match(r"^(?:remind me\b|(?:set|start|create|cancel|delete|remove|stop) .*\b(?:timers?|reminders?)\b)", lower):
            return _HELP
        return None
