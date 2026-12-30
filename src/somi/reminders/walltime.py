import re
from datetime import datetime, timedelta

_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _parse_time(s: str) -> tuple[int, int]:
    hours = "one two three four five six seven eight nine ten eleven twelve".split()
    first, _, rest = s.partition(" ")
    if first in hours:
        s = f"{hours.index(first) + 1} {rest}"
    if s in ("noon", "midnight"):
        return (12 if s == "noon" else 0), 0
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)", s)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if not 1 <= h <= 12 or mi > 59:
            raise ValueError("invalid time")
        if m.group(3)[0] == "a" and h == 12:
            h = 0
        elif m.group(3)[0] == "p" and h != 12:
            h += 12
        return h, mi
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s)
    if not m:
        raise ValueError("invalid time")
    h, mi = int(m.group(1)), int(m.group(2))
    if not (h == 0 or 13 <= h <= 23) or mi > 59:
        raise ValueError("invalid or ambiguous time")
    return h, mi


def parse_when(text: str, now: datetime) -> tuple[datetime, int]:
    if not isinstance(text, str) or not isinstance(now, datetime) or now.tzinfo is not None:
        raise ValueError("invalid arguments")
    s = " ".join(text.strip().lower().split())
    wp = "|".join(_WEEKDAYS)
    patterns = (
        (r"every day at (.+)", 1, "daily"),
        (rf"every ({wp}) at (.+)", 7, "weekly"),
        (rf"({wp}) at (.+)", 0, "weekday"),
        (r"today at (.+)", 0, "today"),
        (r"tomorrow at (.+)", 0, "tomorrow"),
        (r"at (.+) tomorrow", 0, "tomorrow"),
        (r"at (.+) today", 0, "today"),
        (r"at (.+)", 0, "at"),
    )
    recur = kind = tstr = wd = None
    for pat, rec, k in patterns:
        m = re.fullmatch(pat, s)
        if m:
            recur, kind = rec, k
            if k in ("weekly", "weekday"):
                wd, tstr = m.group(1), m.group(2)
            else:
                tstr = m.group(1)
            break
    if kind is None:
        raise ValueError("unrecognised schedule")
    h, mi = _parse_time(tstr.strip())
    when = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if kind == "tomorrow":
        when += timedelta(days=1)
    elif kind in ("weekday", "weekly"):
        when += timedelta(days=(_WEEKDAYS.index(wd) - now.weekday()) % 7)
        if when <= now:
            when += timedelta(days=7)
    elif kind == "today":
        if when <= now:
            raise ValueError("that time has passed today")
    elif when <= now:
        when += timedelta(days=1)
    return when, recur
