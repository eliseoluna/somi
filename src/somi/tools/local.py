"""Handle only complete, unambiguous English requests without an LLM call."""

from decimal import Decimal
import re

from somi.tools.registry import invoke

_CITIES = {
    "tokyo": "Asia/Tokyo", "london": "Europe/London", "new york": "America/New_York",
    "los angeles": "America/Los_Angeles", "paris": "Europe/Paris", "utc": "UTC",
}
_UNITS = {
    "celsius": "degrees Celsius", "fahrenheit": "degrees Fahrenheit", "kelvin": "kelvin",
    "mi": "miles", "km": "kilometers", "m": "meters", "ft": "feet",
    "kg": "kilograms", "lb": "pounds",
}
_ALIASES = {**{key: key for key in _UNITS}, "c": "celsius", "f": "fahrenheit",
            "foot": "ft", "feet": "ft", "lbs": "lb"}
for key, name in _UNITS.items():
    if name.endswith("s") and not name.startswith("degrees"):
        _ALIASES[name] = _ALIASES[name[:-1]] = key

_NUMBER = r"-?[0-9]+(?:\.[0-9]+)?"


def _spoken(value):
    number = Decimal(value)
    if len(value) <= 14 or "." not in value or number.adjusted() >= 20:
        return value
    rounded = round(number, 6)
    if rounded == 0 or rounded == number:
        return value
    return "approximately " + format(rounded, "f").rstrip("0").rstrip(".")


def local_reply(text):
    if len(text) > 180:
        return None
    query = " ".join(text.lower().replace("’", "'").split()).rstrip("?.!")
    clock = re.fullmatch(r"(what time is it|what's the time|what is the time)(?: in (.+))?", query)
    if clock and (not clock[2] or clock[2] in _CITIES):
        value = invoke("current_time", {"zone": _CITIES.get(clock[2], "")})
        return "It's " + value.split(" at ")[1] + "."
    if query in ("what's the date", "what is the date", "what's today's date",
                 "what is today's date", "what day is it", "what day is it today"):
        return "Today is " + invoke("current_time", {}).split(" at ")[0] + "."

    until = re.fullmatch(r"how many days (?:until|till) (christmas|new year's day|[0-9]{4}-[0-9]{2}-[0-9]{2})", query)
    if until:
        date = {"christmas": "12-25", "new year's day": "01-01"}.get(until[1], until[1])
        try:
            days = invoke("days_until", {"date": date})
        except ValueError:
            return "That date isn't valid."
        if days == 0:
            return "That's today."
        unit = "day" if abs(days) == 1 else "days"
        return f"That's in {days} {unit}." if days > 0 else f"That was {-days} {unit} ago."

    body = re.sub(r"^(?:what is|what's|calculate|convert|how much is) ", "", query)
    conversion = re.fullmatch(
        rf"({_NUMBER})\s*(?:°|degrees? )?([a-z]+) (?:in|to) (?:degrees? )?([a-z]+)", body)
    if conversion and conversion[2] in _ALIASES and conversion[3] in _ALIASES:
        target = _ALIASES[conversion[3]]
        try:
            value = invoke("convert", {"value": conversion[1],
                                       "source": _ALIASES[conversion[2]], "target": target})
        except ValueError:
            return "I can't convert those values."
        unit = _UNITS[target]
        if value in ("1", "-1"):
            if unit.startswith("degrees "):
                unit = unit.replace("degrees ", "degree ")
            else:
                unit = unit.replace("feet", "foot").removesuffix("s")
        return f"That's {value} {unit}."

    percent = re.fullmatch(rf"({_NUMBER})\s*(?:percent|%) of ({_NUMBER})", body)
    if percent:
        body = f"{percent[1]}/100*{percent[2]}"
    else:
        for word, symbol in (("plus", "+"), ("minus", "-"), ("times", "*"),
                             ("multiplied by", "*"), ("divided by", "/")):
            body = re.sub(rf"\b{word}\b", symbol, body)
        body = body.translate(str.maketrans("×÷−", "*/-"))
        if not re.fullmatch(r"[0-9+*/(). -]+", body) or not re.search(r"[0-9)] *[+*/-]", body):
            return None
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", body):
            return None
    try:
        result = invoke("calculate", {"expression": body})
    except ValueError:
        return "I can't calculate that expression."
    return f"The answer is {_spoken(result)}."
