from datetime import datetime


def render_hour(row: dict, instant: datetime, imperial: bool) -> str:
    hour = instant.hour % 12 or 12
    period = "AM" if instant.hour < 12 else "PM"
    unit = "Fahrenheit" if imperial else "Celsius"
    degrees = "degree" if abs(row["degrees"]) == 1 else "degrees"
    return (
        f"{instant.strftime('%A')} at {hour} {period}, "
        f"{row['conditions']}, {row['degrees']} {degrees} {unit}, "
        f"{round(row['precipitation_percent'])} percent chance of precipitation."
    )
