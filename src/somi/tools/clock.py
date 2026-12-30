"""Small, locale-independent clock helpers."""

from __future__ import annotations

import re
from datetime import date as _date
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_UTC = timezone.utc

_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ZONE_RE = re.compile(r"[A-Za-z0-9_+\-]+(?:/[A-Za-z0-9_+\-]+)*")


def _resolve_zone(zone: str) -> ZoneInfo | None:
    if not isinstance(zone, str):
        raise ValueError("invalid zone")
    if zone == "":
        return None
    # Accept only IANA-style keys, never paths or path traversal.
    if _ZONE_RE.fullmatch(zone) is None:
        raise ValueError("invalid zone")
    try:
        return ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError("invalid zone") from None


def _as_utc(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(_UTC)
    if (
        not isinstance(now, datetime)
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ValueError("invalid now")
    return now.astimezone(_UTC)


def _to_local(utc_instant: datetime, zone: ZoneInfo | None) -> datetime:
    if zone is None:
        return utc_instant.astimezone()
    return utc_instant.astimezone(zone)


def _parse_date(value: str) -> _date:
    if not isinstance(value, str) or _DATE_RE.fullmatch(value) is None:
        raise ValueError("invalid date")
    try:
        return _date(int(value[:4]), int(value[5:7]), int(value[8:]))
    except ValueError:
        raise ValueError("invalid date") from None


def _format_local(value: datetime) -> str:
    hour = value.hour % 12 or 12
    meridiem = "AM" if value.hour < 12 else "PM"
    weekday = _WEEKDAYS[value.weekday()]
    month = _MONTHS[value.month - 1]
    return (
        f"{weekday}, {month} {value.day}, {value.year} at "
        f"{hour}:{value.minute:02d} {meridiem}"
    )


def current_time(zone: str = "", *, now: datetime | None = None) -> str:
    """Return the localized weekday, date, year, and 12-hour time.

    An empty ``zone`` selects the system local timezone; otherwise ``zone``
    must be a valid IANA timezone name. ``now`` must be timezone-aware when
    supplied and is normalized to UTC; it defaults to the current UTC time.
    """
    tz = _resolve_zone(zone)
    local = _to_local(_as_utc(now), tz)
    return _format_local(local)


def days_until(
    date: str, zone: str = "", *, now: datetime | None = None
) -> int:
    """Return the signed local-calendar-day difference to ``date``.

    ``date`` accepts YYYY-MM-DD or MM-DD for the next occurrence. ``zone`` and
    ``now`` follow the same rules as in :func:`current_time`. DST transitions
    do not affect the result because the difference is between calendar dates.
    """
    tz = _resolve_zone(zone)
    today = _to_local(_as_utc(now), tz).date()
    if isinstance(date, str) and re.fullmatch(r"[0-9]{2}-[0-9]{2}", date):
        annual = _parse_date("2000-" + date)
        for year in range(today.year, min(today.year + 9, 10000)):
            try:
                target = annual.replace(year=year)
            except ValueError:  # February 29 in a non-leap year
                continue
            if target >= today:
                return (target - today).days
        raise ValueError("invalid date")
    target = _parse_date(date)
    return (target - today).days
