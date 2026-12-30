"""Calendar values shared by read-only providers and local views."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo


@dataclass(frozen=True, order=True)
class TimeRange:
    """A nonempty interval including start and excluding end, in UTC."""

    start: datetime
    end: datetime

    def __post_init__(self):
        for name in ("start", "end"):
            value = getattr(self, name)
            if not isinstance(value, datetime) or value.utcoffset() is None:
                raise ValueError("Expected a timezone-aware datetime.")
            # Convert before comparing. The same wall time can occur twice.
            object.__setattr__(self, name, value.astimezone(UTC))
        if self.start >= self.end:
            raise ValueError("End must follow start.")

    @classmethod
    def days(cls, start: date, end: date, zone: ZoneInfo) -> "TimeRange":
        """Resolve each midnight separately in the calendar's time zone."""
        if type(start) is not date or type(end) is not date:
            raise ValueError("Expected calendar dates.")
        return cls(datetime.combine(start, time.min, tzinfo=zone),
                   datetime.combine(end, time.min, tzinfo=zone))

    def overlaps(self, other: "TimeRange") -> bool:
        return self.start < other.end and other.start < self.end


@dataclass(frozen=True, kw_only=True)
class Event:
    """One resolved occurrence. Instances of a series have distinct IDs."""

    occurrence_id: str = field(repr=False)
    when: TimeRange
    title: str = field(default="", repr=False)
    series_id: str | None = field(default=None, repr=False)
    all_day: bool = False
    busy: bool = True
    cancelled: bool = False

    def __post_init__(self):
        if not isinstance(self.occurrence_id, str) or not self.occurrence_id.strip():
            raise ValueError("Missing calendar occurrence ID.")
        if not isinstance(self.when, TimeRange) or not isinstance(self.title, str):
            raise ValueError("Invalid calendar event.")
        if any(type(v) is not bool for v in (self.all_day, self.busy, self.cancelled)):
            raise ValueError("Invalid calendar flags.")
