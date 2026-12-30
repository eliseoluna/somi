"""Expand dollar prices into speech-friendly English text."""

from __future__ import annotations

import re

_INT = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
_AMOUNT = rf"(?:{_INT}(?:\.\d+)?|\.\d+)"
_SCALE = r"(?:thousand|million|billion|trillion)"
_PRICE_RE = re.compile(
    rf"""
    (?<![\w$\\])\$\s*
    (?:
        (?P<scaled_amount>{_AMOUNT})\s*(?P<scale>{_SCALE})\b
        |
        (?P<dollars>{_INT})(?:\.(?P<cents>\d{{1,2}}))?
        (?!\w|[.,]\d|[- \t]*{_SCALE})
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


def expand_prices(text: str) -> str:
    """Replace dollar prices in *text* with spoken English forms."""

    def replace(match: re.Match[str]) -> str:
        scale = match.group("scale")
        if scale:
            return f"{match.group('scaled_amount')} {scale.lower()} dollars"

        dollars = match.group("dollars")
        cents = match.group("cents") or ""
        dollar_value = dollars.replace(",", "").lstrip("0") or "0"
        cent_value = int(cents.ljust(2, "0")) if cents else 0

        if dollar_value == "0" and cent_value:
            return f"{cent_value} cent" + ("" if cent_value == 1 else "s")

        result = f"{dollars} dollar" + ("" if dollar_value == "1" else "s")
        if cent_value:
            result += f" and {cent_value} cent" + ("" if cent_value == 1 else "s")
        return result

    return _PRICE_RE.sub(replace, text)
