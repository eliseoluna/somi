"""Map Open-Meteo WMO weather codes to concise English descriptions."""

_DESCRIPTIONS: dict[int, str] = {
    0: "Clear skies",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorms",
    96: "Thunderstorms with slight hail",
    99: "Thunderstorms with heavy hail",
}


def condition(code: int) -> str:
    """Return the English description for an Open-Meteo WMO weather code."""
    if type(code) is not int:
        raise ValueError("Invalid weather code")
    try:
        return _DESCRIPTIONS[code]
    except KeyError:
        raise ValueError(f"Unknown WMO weather code: {code}") from None
