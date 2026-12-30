"""Unit conversion using Decimal arithmetic."""

import re
from decimal import Decimal, ROUND_HALF_UP, localcontext

_UNITS = {
    "celsius": "temperature",
    "fahrenheit": "temperature",
    "kelvin": "temperature",
    "km": "length",
    "mi": "length",
    "m": "length",
    "ft": "length",
    "kg": "mass",
    "lb": "mass",
}

_FACTORS = {
    "km": Decimal("1000"),
    "mi": Decimal("1609.344"),
    "m": Decimal("1"),
    "ft": Decimal("0.3048"),
    "kg": Decimal("1"),
    "lb": Decimal("0.45359237"),
}

_ABSOLUTE_ZERO = {
    "celsius": Decimal("-273.15"),
    "fahrenheit": Decimal("-459.67"),
    "kelvin": Decimal("0"),
}

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
_QUANTUM = Decimal("0.000001")
_ERROR = "invalid conversion"


def _to_celsius(value: Decimal, unit: str) -> Decimal:
    if unit == "celsius":
        return value
    if unit == "fahrenheit":
        return (value - Decimal("32")) * Decimal("5") / Decimal("9")
    return value - Decimal("273.15")


def _from_celsius(value: Decimal, unit: str) -> Decimal:
    if unit == "celsius":
        return value
    if unit == "fahrenheit":
        return value * Decimal("9") / Decimal("5") + Decimal("32")
    return value + Decimal("273.15")


def convert(value: str, source: str, target: str) -> str:
    """Convert a decimal string between compatible allowed units."""
    if not all(isinstance(arg, str) for arg in (value, source, target)):
        raise ValueError(_ERROR)
    if _DECIMAL.fullmatch(value) is None:
        raise ValueError(_ERROR)
    digit_count = sum("0" <= char <= "9" for char in value)
    if not 1 <= digit_count <= 12:
        raise ValueError(_ERROR)

    source_dim = _UNITS.get(source)
    target_dim = _UNITS.get(target)
    if source_dim is None or target_dim is None or source_dim != target_dim:
        raise ValueError(_ERROR)

    amount = Decimal(value)
    with localcontext() as ctx:
        ctx.prec = 50
        if source_dim == "temperature":
            if amount < _ABSOLUTE_ZERO[source]:
                raise ValueError(_ERROR)
            if source == target:
                result = amount
            else:
                result = _from_celsius(_to_celsius(amount, source), target)
        elif source == target:
            result = amount
        else:
            result = amount * _FACTORS[source] / _FACTORS[target]
        rounded = result.quantize(_QUANTUM, rounding=ROUND_HALF_UP)

    if rounded == 0:
        return "0"
    text = format(rounded, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text
