"""Provider-independent, read-only calendar interface."""

from .manager import CalendarManager, Schedule
from .models import Event, TimeRange
from .provider import CalendarProvider, CalendarUnavailable

__all__ = [
    "CalendarManager",
    "CalendarProvider",
    "CalendarUnavailable",
    "Event",
    "Schedule",
    "TimeRange",
]
