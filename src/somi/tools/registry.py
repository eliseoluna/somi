"""Closed set of read-only local tools and their provider schemas."""

from dataclasses import dataclass
import json
from typing import Callable
from somi import dev

from somi.tools.calculator import calculate
from somi.tools.clock import current_time, days_until
from somi.tools.conversion import convert
from somi.tools.weather.forecast import DAYS, DETAILS
from somi.tools.weather.routing import WeatherTurn


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    fields: dict[str, str]
    handler: Callable
    optional: tuple[str, ...] = ()
    permission: str = "automatic"
    network: bool = False

    def schema(self):
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": {
                "type": "object", "additionalProperties": False,
                "properties": {k: {"type": "string", "description": v}
                               for k, v in self.fields.items()},
                "required": [k for k in self.fields if k not in self.optional],
            },
        }}


_ZONE = "IANA timezone such as Asia/Tokyo. Omit for the user's local time."
_UNIT = "One of celsius, fahrenheit, kelvin, km, mi, m, ft, kg, lb."
TOOLS = {tool.name: tool for tool in (
    Tool("current_time", "Get the current weekday, date and time.", {"zone": _ZONE},
         current_time, ("zone",)),
    Tool("days_until", "Get signed calendar days from today to a date.",
         {"date": "YYYY-MM-DD or MM-DD for the next occurrence", "zone": _ZONE},
         days_until, ("zone",)),
    Tool("calculate", "Calculate arithmetic, percentages and shares.",
         {"expression": "Decimal numbers, parentheses and + - * / only. For 18% of 245 use 18/100*245."},
         calculate),
    Tool("convert", "Convert temperature, distance or mass.",
         {"value": "Decimal number as text", "source": _UNIT, "target": _UNIT}, convert),
)}


_WEATHER_FIELDS = {
    "day": "One of " + ", ".join(DAYS),
    "detail": "One of " + ", ".join(DETAILS) + ". Use hourly for parts of the day.",
    "city": "Only a city explicitly named in this request. Otherwise omit.",
    "region": "Full region if explicitly supplied.",
    "country": "Country name or two-letter code if explicitly supplied.",
}
_WEATHER = Tool("weather", "Read an Open-Meteo forecast for weather or outdoor advice. "
                "Omit location for local weather or follow-ups. Report stale data and errors.",
                _WEATHER_FIELDS, WeatherTurn.request, tuple(_WEATHER_FIELDS),
                permission="weather", network=True)


def _available(weather):
    for tool in TOOLS.values():
        if tool.permission == "automatic" and not tool.network:
            yield tool
    if weather is not None:
        yield _WEATHER


def schemas(weather=None):
    return [tool.schema() for tool in _available(weather)]


def invoke(name, arguments, weather=None):
    tool = next((t for t in _available(weather) if t.name == name), None)
    if not tool:
        raise ValueError("Unavailable tool.")
    dev.show("Tool", tool.name)
    if not isinstance(arguments, dict) or arguments.keys() - tool.fields.keys():
        raise ValueError("Unexpected arguments.")
    if tool.fields.keys() - arguments.keys() - set(tool.optional):
        raise ValueError("Missing argument.")
    if any(not isinstance(v, str) or len(v) > 120 for v in arguments.values()):
        raise ValueError("Invalid argument.")
    if tool is _WEATHER:
        return tool.handler(weather, **arguments)
    return tool.handler(**arguments)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key.")
    return obj


def result(name, raw, weather=None):
    try:
        arguments = json.loads(raw, object_pairs_hook=_unique)
        return json.dumps({"result": invoke(name, arguments, weather)})
    except (ValueError, ArithmeticError, RecursionError):
        dev.show("Tool", "request rejected")
        return '{"error":"Invalid or unavailable tool request. Ask for clarification."}'
