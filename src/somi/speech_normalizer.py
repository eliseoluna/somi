"""English speech formatting. Leave the provider's original text in history."""

from decimal import Decimal
import re

from somi.money import expand_prices

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "−": "-"})
_UNSUPPORTED = re.compile(r"""[^\w\s.,!?;:'"\-$%°+=×÷*/&]""")
_DECIMAL = re.compile(r"(?<![\w.])([0-9]+(?:,[0-9]{3})*)?\.([0-9]+)(?![0-9]|\.[0-9])")
_DIGITS = "zero one two three four five six seven eight nine".split()
_TEMP = re.compile(r"(?<=\d)\s*(?:°|degrees?\s+)\s*([CF])\b", re.I)
_LONG_TEMP = re.compile(
    r"(?<![\w.,-])-?[0-9]{1,12}\.[0-9]{4,}(?=\s*(?:degrees? (?:Celsius|Fahrenheit)|kelvin)\b)",
    re.I,
)


def clean_chunk(chunk):
    """Only character substitutions are safe before sentence assembly."""
    return _UNSUPPORTED.sub(" ", chunk.translate(_QUOTES))


def _temperature(match):
    scale = "Fahrenheit" if match[1].upper() == "F" else "Celsius"
    number = match.string[:match.start()]
    unit = "degree" if re.search(r"(?<![\d.])1$", number) else "degrees"
    return f" {unit} {scale}"


def _decimal(match):
    # Kokoro treats a literal decimal point as a pause and groups the digits.
    fraction = " ".join(_DIGITS[int(digit)] for digit in match[2])
    return f"{match[1] or '0'} point {fraction}"


def _short_temperature(match):
    value = Decimal(match[0])
    rounded = round(value, 2)
    if not rounded or rounded == value:
        return match[0]
    number = format(rounded, "f").rstrip("0").rstrip(".")
    if re.search(r"\b(?:about|approximately|roughly|around)\s+$", match.string[:match.start()], re.I):
        return number
    return "about " + number


def normalize_sentence(text):
    """Expand units and operators once the full sentence is available."""
    text = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " times ", text)
    text = text.replace("*", " ").replace("&", " and ")
    text = re.sub(r"(?<![\d/])24/7(?![\d/])", "twenty four seven", text)
    text = re.sub(r"(?<=\d)\s+/\s+(?=\d)", " divided by ", text)
    text = text.replace("/", " slash ")
    text = _TEMP.sub(_temperature, text)
    text = _LONG_TEMP.sub(_short_temperature, text)
    text = expand_prices(text)
    text = re.sub(r"(?<=\d)\s*%", " percent", text)
    text = re.sub(r"(?<=\d)\s+-\s+(?=\d)", " minus ", text)
    text = _DECIMAL.sub(_decimal, text)
    text = re.sub(r"(?<!\w)-(?=\d)", "minus ", text)
    for symbol, word in (("+", "plus"), ("=", "equals"), ("×", "times"), ("÷", "divided by")):
        text = text.replace(symbol, f" {word} ")
    return " ".join(text.split())
