"""Local read-only calendar queries."""

from dataclasses import dataclass, field
from datetime import timedelta

from .availability import busy_ranges, free_ranges
from .models import Event, TimeRange
from .provider import CalendarProvider, CalendarReconnect, CalendarUnavailable


@dataclass(frozen=True)
class Schedule:
    """One complete snapshot. Availability results contain only times."""

    window: TimeRange
    events: tuple[Event, ...] = field(repr=False)

    def busy(self) -> tuple[TimeRange, ...]:
        return busy_ranges(self.window, (e.when for e in self.events if e.busy))

    def free(self, minimum: timedelta = timedelta(0)) -> tuple[TimeRange, ...]:
        return free_ranges(self.window, (e.when for e in self.events if e.busy), minimum)


def _read(provider: CalendarProvider, window: TimeRange) -> list[Event]:
    # Page boundaries may repeat an occurrence. Conflicting copies are ambiguous.
    seen: dict[str, Event] = {}
    try:
        for event in provider.events(window):
            if not isinstance(event, Event):
                raise CalendarUnavailable()
            if seen.setdefault(event.occurrence_id, event) != event:
                raise CalendarUnavailable()
    except CalendarReconnect:
        raise CalendarReconnect() from None
    except Exception:
        # Adapter errors may contain private URLs, titles or account details.
        raise CalendarUnavailable() from None
    return [e for e in seen.values() if not e.cancelled and e.when.overlaps(window)]


class CalendarManager:
    def __init__(self, provider: CalendarProvider, *others: CalendarProvider):
        self._providers = (provider, *others)

    def schedule(self, window: TimeRange) -> Schedule:
        """Read all configured sources or fail without returning partial results."""
        events = [e for provider in self._providers for e in _read(provider, window)]
        events.sort(key=lambda event: event.when)
        return Schedule(window, tuple(events))
