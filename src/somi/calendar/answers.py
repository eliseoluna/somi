"""Build spoken answers in the computer's local time, without an LLM."""

from calendar import monthrange
from datetime import UTC, datetime, time, timedelta

from .manager import CalendarManager, Schedule
from .models import TimeRange
from .provider import CalendarUnavailable
from .queries import Query, WEEKDAYS
from .title import spoken_title

_PERIODS = {"morning": (6, 12), "afternoon": (12, 18), "evening": (18, 22)}
_DAY = timedelta(days=1)


def _dates(day, today):
    if not day:
        return today, 30
    if day == "today":
        return today, 1
    if day == "tomorrow":
        return today + _DAY, 1
    if day == "this week":
        return today, 7 - today.weekday()
    if day == "next week":
        return today + (7 - today.weekday()) * _DAY, 7
    if day in ("this month", "next month"):
        remaining = monthrange(today.year, today.month)[1] - today.day + 1
        if day == "this month":
            return today, remaining
        first = today + remaining * _DAY
        return first, monthrange(first.year, first.month)[1]
    weekday = WEEKDAYS.index(day.split()[-1])
    offset = weekday - today.weekday()
    if day.startswith("next "):
        offset += 7
    elif not day.startswith("this "):
        offset %= 7
    return today + offset * _DAY, 1


def _windows(query, now, zone):
    first, count = _dates(query.day, now.astimezone(zone).date())
    hours = _PERIODS.get(query.period, (9, 17) if query.kind == "slot" else (0, 24))
    for index in range(count):
        midnight = datetime.combine(first + index * _DAY, time.min, tzinfo=zone)
        # Resolve each wall time independently, including on DST transition days.
        start, end = ((midnight + timedelta(hours=h)).astimezone(UTC) for h in hours)
        if query.kind != "schedule":
            start = max(start, now)
        if start < end:
            yield TimeRange(start, end)


def _clock(value, zone):
    local = value.astimezone(zone)
    if not local.hour and not local.minute:
        return "midnight"
    return local.strftime("%I:%M %p").lstrip("0")


def _day(value, zone):
    local = value.astimezone(zone)
    return f"{local:%A, %B} {local.day}"


def _availability(query, schedule, windows, zone):
    length = timedelta(minutes=query.minutes)
    gaps = []
    limit = 1 if length else 3
    for window in windows:
        for gap in Schedule(window, schedule.events).free(length):
            start = gap.start.replace(second=0, microsecond=0)
            if start < gap.start:
                start += timedelta(minutes=1)
            end = gap.end.replace(second=0, microsecond=0)
            if start >= end or end - start < length:
                continue
            if length:
                end = start + length
            gaps.append(f"{_day(start, zone)} from {_clock(start, zone)} to {_clock(end, zone)}")
            if len(gaps) == limit:
                break
        if len(gaps) == limit:
            break
    if not gaps:
        if length and not query.period:
            return "I couldn't find a long enough opening between 9 AM and 5 PM."
        return "I couldn't find an opening in that time."
    if length:
        return f"You're free on {gaps[0]}."
    return "You're free on " + ", and ".join(gaps) + "."


def answer(query: Query, manager: CalendarManager, *, now=None, zone=None) -> str:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    windows = list(_windows(query, now, zone))
    if not windows:
        return "That time has already passed."
    try:
        schedule = manager.schedule(TimeRange(windows[0].start, windows[-1].end))
    except CalendarUnavailable:
        return "I couldn't check your calendar. Check your connection and calendar sign-in."
    if query.kind in ("slot", "free"):
        return _availability(query, schedule, windows, zone)

    events = [event for event in schedule.events
              if any(event.when.overlaps(window) for window in windows)
              and (query.kind != "next" or event.when.start >= now)]
    if not events:
        if not query.day:
            return "You have no upcoming events in the next 30 calendar days."
        return "There are no matching events on your calendar for that time."

    lines = []
    for event in events[:1 if query.kind == "next" else 4]:
        start = event.when.start
        timing = "all day" if event.all_day else "at " + _clock(start, zone)
        title = spoken_title(event.title).rstrip(".!?")
        if query.kind == "schedule" and start < windows[0].start:
            lines.append(f"Continuing from {_day(start, zone)}, {title}.")
            continue
        lines.append(f"{_day(start, zone)}, {timing}, {title}.")
    if query.kind == "next":
        return "Your next event is " + lines[0]
    if len(events) > len(lines):
        lines.append(f"You have {len(events) - len(lines)} more events.")
    return " ".join(lines)
