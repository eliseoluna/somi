"""Translate voice-assistant style preferences into fixed prompt instructions."""

_TONE_INSTRUCTIONS = {
    "warm": "Use a warm, friendly tone.",
    "direct": "Use a direct, concise tone.",
    "playful": "Use a playful, upbeat tone.",
}

_LENGTH_INSTRUCTIONS = {
    "standard": "Respond in two or three sentences.",
    "brief": "Respond in one sentence.",
    "detailed": "Respond in up to six sentences.",
}

_UNIT_INSTRUCTIONS = {
    "metric": "Use metric units.",
    "imperial": "Use imperial units.",
}


def _normalize(value: str, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Invalid {field}")
    return value.strip().lower()


def style_prompt(tone: str, length: str, units: str) -> str:
    """Build fixed prompt instructions from normalized style preferences."""
    tone = _normalize(tone, "tone")
    length = _normalize(length, "length")
    units = _normalize(units, "units")

    if tone not in _TONE_INSTRUCTIONS and tone != "neutral":
        raise ValueError("Invalid tone")
    if length not in _LENGTH_INSTRUCTIONS:
        raise ValueError("Invalid length")
    if units not in _UNIT_INSTRUCTIONS and units != "default":
        raise ValueError("Invalid units")

    instructions = []
    if tone != "neutral":
        instructions.append(_TONE_INSTRUCTIONS[tone])
    instructions.append(_LENGTH_INSTRUCTIONS[length])
    if units != "default":
        instructions.append(_UNIT_INSTRUCTIONS[units])
    return " ".join(instructions)
