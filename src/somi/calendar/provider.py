"""Read-only boundary for calendar adapters."""

from collections.abc import Iterable
from typing import Protocol

from .models import Event, TimeRange


class CalendarUnavailable(Exception):
    """A complete answer could not be obtained. Never report this as free time."""

    def __init__(self):
        super().__init__("Calendar data is unavailable.")


class CalendarReconnect(CalendarUnavailable):
    """Calendar access requires fresh user authorization."""


class CalendarProvider(Protocol):
    def events(self, window: TimeRange) -> Iterable[Event]:
        """Return every occurrence overlapping the window, including carry-ins.

        Fetch all pages, expand recurrence and apply exceptions before returning
        the final state of each occurrence. Resolve all-day dates in the source
        calendar's zone. IDs must be unique within this provider. Raise
        CalendarUnavailable for incomplete data, including a failed later page.
        """
        ...
