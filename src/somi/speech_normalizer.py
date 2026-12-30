"""English speech formatting. Leave the provider's original text in history."""

import re

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "−": "-"})
_UNSUPPORTED = re.compile(r"""[^\w\s.,!?;:'"\-$%°+=×÷]""")
_PRICE = re.compile(r"\$\s*(\d+(?:,\d{3})*)(?:\.(\d{1,2}))?(?!\d|\.\d)")
_TEMP = re.compile(r"(?<=\d)\s*(?:°|degrees?\s+)\s*([CF])\b", re.I)


def clean_chunk(chunk):
    """Only character substitutions are safe before sentence assembly."""
    return _UNSUPPORTED.sub(" ", chunk.translate(_QUOTES))


def _price(match):
    dollars, fraction = match.groups()
    units = "dollar" if dollars == "1" else "dollars"
    cents = int((fraction or "").ljust(2, "0"))
    if not cents:
        return f"{dollars} {units}"
    change = f"{cents} cent" + ("" if cents == 1 else "s")
    return change if dollars == "0" else f"{dollars} {units} and {change}"


def _temperature(match):
    scale = "Fahrenheit" if match[1].upper() == "F" else "Celsius"
    number = match.string[:match.start()]
    unit = "degree" if re.search(r"(?<![\d.])1$", number) else "degrees"
    return f" {unit} {scale}"


def normalize_sentence(text):
    """Expand units and operators once the full sentence is available."""
    text = _TEMP.sub(_temperature, text)
    text = _PRICE.sub(_price, text)
    text = re.sub(r"(?<=\d)\s*%", " percent", text)
    text = re.sub(r"(?<=\d)\s+-\s+(?=\d)", " minus ", text)
    text = re.sub(r"(?<!\w)-(?=\d)", "minus ", text)
    for symbol, word in (("+", "plus"), ("=", "equals"), ("×", "times"), ("÷", "divided by")):
        text = text.replace(symbol, f" {word} ")
    return " ".join(text.split())
