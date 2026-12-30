def _degrees(celsius: float, imperial: bool) -> str:
    value = round(celsius * 9 / 5 + 32) if imperial else round(celsius)
    unit = "degree" if abs(value) == 1 else "degrees"
    return f"{value} {unit} {'Fahrenheit' if imperial else 'Celsius'}"


def _phrase(summary: str) -> str:
    summary = summary.strip().rstrip(".!")
    return summary[:1].lower() + summary[1:] if summary else ""


def current(summary: str, temp: float, feels: float, imperial: bool) -> str:
    text = f"It's currently {_degrees(temp, imperial)}"
    description = _phrase(summary)
    if description:
        text += f" and {description}" if description.endswith(("cloudy", "clear", "overcast")) else f" with {description}"
    text += "."
    if abs(feels - temp) >= 2 - 1e-9:
        text += f" It feels like {_degrees(feels, imperial)}."
    return text


def daily(day: str, summary: str, low: float, high: float, chance: int, imperial: bool) -> str:
    day = day.strip() or "Today"
    day = day[:1].upper() + day[1:]
    description = _phrase(summary)
    high_text = _degrees(high, imperial)
    low_text = _degrees(low, imperial)
    chance_text = f"The chance of precipitation peaks at {chance} percent."
    if description:
        outlook = (f"{day} will be {description}" if description.endswith(("cloudy", "clear", "overcast"))
                   else f"Expect {description} on {day}")
        return (
            f"{outlook}, with a high of {high_text} "
            f"and a low of {low_text}. {chance_text}"
        )
    return f"{day} will have a high of {high_text} and a low of {low_text}. {chance_text}"
