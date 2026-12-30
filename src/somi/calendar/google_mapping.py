from datetime import date, datetime
from zoneinfo import ZoneInfo

from .models import Event, TimeRange


def _dt(value: object) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("malformed dateTime") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("naive dateTime")
    return parsed


def _d(value: object) -> date:
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        raise ValueError("malformed date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("malformed date") from exc


def parse_event(item: dict, zone: ZoneInfo) -> Event | None:
    if not isinstance(item, dict):
        raise ValueError("invalid event")
    if item.get("status") == "cancelled":
        return None
    start, end = item.get("start"), item.get("end")
    if not isinstance(start, dict) or not isinstance(end, dict):
        raise ValueError("missing event bounds")
    if "dateTime" in start or "dateTime" in end:
        if "date" in start or "date" in end:
            raise ValueError("malformed event bounds")
        start_dt, end_dt = _dt(start.get("dateTime")), _dt(end.get("dateTime"))
        when, all_day = TimeRange(start_dt, end_dt), False
    elif "date" in start and "date" in end:
        start_date, end_date = _d(start.get("date")), _d(end.get("date"))
        when, all_day = TimeRange.days(start_date, end_date, zone), True
    else:
        raise ValueError("malformed event bounds")
    occurrence_id = item.get("id")
    if not isinstance(occurrence_id, str):
        raise ValueError("missing event id")
    title = item.get("summary", "")
    series_id = item.get("recurringEventId")
    if not isinstance(title, str) or (series_id is not None and not isinstance(series_id, str)):
        raise ValueError("malformed event metadata")
    return Event(
        occurrence_id=occurrence_id,
        when=when,
        title=title,
        series_id=series_id,
        busy=item.get("transparency") != "transparent",
        all_day=all_day,
    )
