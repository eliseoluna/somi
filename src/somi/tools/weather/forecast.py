"""Select by destination calendar date. Never pass raw API data to a model."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .client import number
from .conditions import condition
from .hour import render_hour
from .responses import current, daily

WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()
DAYS = ["now", "today", "tomorrow", "weekend", *WEEK]
DETAILS = ["summary", "hourly", "sunrise", "sunset", "uv", "wind"]


def _dates(day, today):
    if day in ("now", "today"):
        return [today]
    if day == "tomorrow":
        return [today + timedelta(days=1)]
    if day == "weekend":
        if today.weekday() == 6:
            return [today]
        saturday = today + timedelta(days=5 - today.weekday())
        return [saturday, saturday + timedelta(days=1)]
    return [today + timedelta(days=(WEEK.index(day) - today.weekday()) % 7)]


def _time(value):
    instant = datetime.fromisoformat(value)
    return instant.strftime("%I:%M %p").lstrip("0")


def _wind(value, imperial):
    speed = number(value, 0, 600)
    return f"{round(speed / 1.609344)} miles per hour" if imperial else f"{round(speed)} kilometers per hour"


def _temp(value):
    return number(value, -150, 100)


def _weather_icon(code, daylight=True):
    if code in (0, 1):
        return "sun" if daylight else "moon"
    if code == 2:
        return "partly" if daylight else "partly-night"
    if code in (45, 48):
        return "fog"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (95, 96, 99):
        return "storm"
    return "cloud" if code == 3 else "rain"


def desktop_forecast(data, imperial, mode, instant=None):
    """Render destination-local daily and hourly rows from one provider snapshot."""
    zone = ZoneInfo(data["timezone"])
    now = (instant or datetime.now(zone)).astimezone(zone)
    today = now.date()
    unit = "°F" if imperial else "°C"

    def temperature(value):
        value = _temp(value)
        return round(value * 1.8 + 32 if imperial else value)

    def rain_text(chance):
        return f"{round(chance)}% precipitation" if chance else "No precipitation forecast"

    daily_data = data["daily"]
    daily_dates = daily_data["time"]
    today_index = daily_dates.index(today.isoformat())
    sunrise, sunset = (daily_data.get(key) for key in ("sunrise", "sunset"))

    def daylight(at):
        if sunrise and sunset:
            return (datetime.fromisoformat(sunrise[today_index]) <= at
                    < datetime.fromisoformat(sunset[today_index]))
        return 6 <= at.hour < 19

    days = []
    for offset in range(1 if mode == "today" else 7):
        day = today + timedelta(days=offset)
        index = daily_dates.index(day.isoformat())
        high, low = (temperature(daily_data[key][index]) for key in ("temperature_2m_max", "temperature_2m_min"))
        chance = number(daily_data["precipitation_probability_max"][index], 0, 100)
        code = daily_data["weather_code"][index]
        description = condition(code)
        days.append({"title": "Today" if offset == 0 else day.strftime("%a, %b %d"),
                     "detail": f"{description} · High {high}{unit} · Low {low}{unit} · {rain_text(chance)}",
                     "icon": _weather_icon(code), "condition": description, "low": low, "high": high,
                     "precipitation": round(chance)})
    hero = {"unit": unit, **days[0]}
    if mode == "week":
        warmest = max(days, key=lambda row: row["high"])
        hero.update(high=warmest["high"], low=min(row["low"] for row in days),
                    icon=warmest["icon"], description=f"Warmest day · {warmest['title']}")
        return {"forecast": "", "weatherRows": days, "weatherHero": hero}
    headline = describe(data, "now", "summary", imperial, instant=now)
    current_data = data["current"]
    current_code = current_data["weather_code"]
    is_daylight = daylight(now.replace(tzinfo=None))
    hero.update(temperature=temperature(current_data["temperature_2m"]),
                feels=temperature(current_data["apparent_temperature"]),
                description=condition(current_code), icon=_weather_icon(current_code, is_daylight),
                night=not is_daylight)
    rows = []
    hourly = data["hourly"]
    for index, stamp in enumerate(hourly["time"]):
        hour = datetime.fromisoformat(stamp)
        if hour.date() != today or hour < now.replace(tzinfo=None, minute=0, second=0, microsecond=0):
            continue
        temp = temperature(hourly["temperature_2m"][index])
        code = hourly["weather_code"][index]
        description = condition(code)
        chance = number(hourly["precipitation_probability"][index], 0, 100)
        rows.append({"title": hour.strftime("%I:%M %p").lstrip("0"), "icon": _weather_icon(code, daylight(hour)),
                     "detail": f"{temp}{unit} · {description} · {rain_text(chance)}", "condition": description,
                     "low": temp, "high": temp, "precipitation": round(chance)})
    return {"forecast": headline, "weatherRows": rows, "weatherHero": hero}


def _hours(data, target, now, imperial):
    rows = []
    for i, stamp in enumerate(data["time"]):
        moment = datetime.fromisoformat(stamp)
        if moment.date() != target or moment < now.replace(minute=0, second=0, microsecond=0):
            continue
        temp = _temp(data["temperature_2m"][i])
        rows.append({
            "hour": moment.hour, "conditions": condition(data["weather_code"][i]),
            "degrees": round(temp * 1.8 + 32 if imperial else temp),
            "precipitation_percent": number(data["precipitation_probability"][i], 0, 100),
            "wind": _wind(data["wind_speed_10m"][i], imperial),
        })
    if not rows:
        raise ValueError
    return {"day": target.isoformat(), "unit": "F" if imperial else "C", "hours": rows}


def describe(data, day, detail, imperial, instant=None, *, at=None):
    tz = ZoneInfo(data["timezone"])
    now = (instant or datetime.now(tz)).astimezone(tz).replace(tzinfo=None)
    if at is not None:
        target = at.astimezone(tz)
        if target.replace(tzinfo=None) < now.replace(minute=0, second=0, microsecond=0):
            return "That hour has already passed."
        if target.date().isoformat() not in data["daily"]["time"]:
            return "That date is outside the available forecast."
        hours = _hours(data["hourly"], target.date(), now, imperial)["hours"]
        matches = [row for row in hours if row["hour"] == target.hour]
        if len(matches) != 1:
            return "I couldn't find a reliable forecast for that hour."
        return render_hour(matches[0], target, imperial)
    if day == "now" and detail in ("summary", "wind"):
        row = data["current"]
        if datetime.fromisoformat(row["time"]).date() != now.date():
            raise ValueError
        if detail == "wind":
            return "Wind speed is " + _wind(row["wind_speed_10m"], imperial) + "."
        return current(condition(row["weather_code"]), _temp(row["temperature_2m"]),
                       _temp(row["apparent_temperature"]), imperial)
    dates = _dates(day, now.date())
    if detail == "hourly":
        return [_hours(data["hourly"], target, now, imperial) for target in dates]
    lines = []
    row = data["daily"]
    for target in dates:
        i = row["time"].index(target.isoformat())
        label = WEEK[target.weekday()].capitalize()
        if detail in ("sunrise", "sunset"):
            lines.append(f"{detail.capitalize()} on {label} is at {_time(row[detail][i])}.")
        elif detail == "uv":
            uv = number(row["uv_index_max"][i], 0, 50)
            lines.append(f"The peak UV index on {label} is {round(uv, 1)}.")
        elif detail == "wind":
            lines.append(f"The peak wind speed on {label} is {_wind(row['wind_speed_10m_max'][i], imperial)}.")
        else:
            lines.append(daily(label, condition(row["weather_code"][i]),
                               _temp(row["temperature_2m_min"][i]), _temp(row["temperature_2m_max"][i]),
                               number(row["precipitation_probability_max"][i], 0, 100), imperial))
    return " ".join(lines)
