"""Closed set of read-only local tools and their provider schemas."""

from dataclasses import dataclass
import json
from typing import Callable

from somi.tools.calculator import calculate
from somi.tools.clock import current_time, days_until
from somi.tools.conversion import convert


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


def allowed(tool):
    return tool.permission == "automatic" and not tool.network


def schemas():
    return [tool.schema() for tool in TOOLS.values() if allowed(tool)]


def invoke(name, arguments):
    tool = TOOLS.get(name)
    if not tool or not allowed(tool):
        raise ValueError("Unavailable tool.")
    if not isinstance(arguments, dict) or arguments.keys() - tool.fields.keys():
        raise ValueError("Unexpected arguments.")
    if tool.fields.keys() - arguments.keys() - set(tool.optional):
        raise ValueError("Missing argument.")
    if any(not isinstance(v, str) or len(v) > 120 for v in arguments.values()):
        raise ValueError("Invalid argument.")
    return tool.handler(**arguments)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key.")
    return obj


def result(name, raw):
    try:
        arguments = json.loads(raw, object_pairs_hook=_unique)
        return json.dumps({"result": invoke(name, arguments)})
    except (ValueError, ArithmeticError, RecursionError):
        return '{"error":"Invalid or unavailable tool request. Ask for clarification."}'
