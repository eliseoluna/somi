"""Parse and format English durations in seconds."""
import re
from decimal import Decimal

MAX_SECONDS = 365 * 24 * 60 * 60

_UNIT_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
_ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9}
_SMALL = {**_ONES, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
          "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
          "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
         "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_WORD = (rf"(?:{'|'.join(_TENS)})(?:[- ](?:{'|'.join(_ONES)}))?"
         rf"|(?:{'|'.join(_SMALL)})")
_TERM = re.compile(
    rf"(?P<num>[0-9]+(?:\.[0-9]+)?|a|an|{_WORD})\s+"
    r"(?P<unit>seconds?|minutes?|hours?|days?)"
)
_SEPARATOR = re.compile(r"\s+(?:and\s+)?")


def _amount(token: str) -> Decimal:
    if token in ("a", "an"):
        return Decimal(1)
    if token[0] in "0123456789":
        return Decimal(token)
    if "-" in token or " " in token:
        tens, ones = token.replace("-", " ").split()
        return Decimal(_TENS[tens] + _ONES[ones])
    return Decimal(_TENS[token] if token in _TENS else _SMALL[token])


def parse_number(text: str) -> int:
    """Small spoken item numbers or an explicit numeric identifier."""
    token = text.lower()
    if not re.fullmatch(rf"[0-9]{{1,9}}|{_WORD}", token):
        raise ValueError("invalid item number")
    return int(_amount(token))


def parse_duration(text: str) -> int:
    if not isinstance(text, str):
        raise ValueError("duration must be a string")
    text = text.strip().lower()
    if not text or len(text) > 120:
        raise ValueError("invalid duration")
    pos, seen, total = 0, set(), Decimal(0)
    while pos < len(text):
        match = _TERM.match(text, pos)
        if match is None:
            raise ValueError("invalid duration")
        value = _amount(match["num"])
        plural = match["unit"].endswith("s")
        unit = match["unit"][:-1] if plural else match["unit"]
        if value <= 0 or unit in seen:
            raise ValueError("invalid duration")
        seen.add(unit)
        total += value * _UNIT_SECONDS[unit]
        pos = match.end()
        if pos < len(text):
            separator = _SEPARATOR.match(text, pos)
            if separator is None:
                raise ValueError("invalid duration")
            pos = separator.end()
    if total > MAX_SECONDS or total != total.to_integral_value():
        raise ValueError("invalid duration")
    return int(total)


def format_duration(seconds: int) -> str:
    if isinstance(seconds, bool) or not isinstance(seconds, int):
        raise ValueError("seconds must be an integer")
    if not 0 <= seconds <= MAX_SECONDS:
        raise ValueError("duration out of range")
    if seconds == 0:
        return "0 seconds"
    parts = []
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60), ("second", 1)):
        amount, seconds = divmod(seconds, size)
        if amount:
            parts.append(f"{amount} {unit}{'' if amount == 1 else 's'}")
    return " ".join(parts)
