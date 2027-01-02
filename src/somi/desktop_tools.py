"""Desktop access to Somi's calendar, scheduler and opt-in forecasts."""

from calendar import monthrange
from datetime import date, datetime, time, timedelta
import sys
from zoneinfo import ZoneInfoNotFoundError

from PySide6.QtCore import QObject, Property, QProcess, Signal, Slot
from pywintypes import error

from somi import settings
from somi.calendar.google import GoogleCalendar
from somi.calendar.manager import CalendarManager
from somi.calendar.models import TimeRange
from somi.calendar.provider import CalendarReconnect, CalendarUnavailable
from somi.tools.weather import Weather
from somi.tools.weather.client import Place
from somi.tools.weather.forecast import desktop_forecast

_TOOLS_MODES = ("auto", "local", "enabled")


def calendar_period(offset, today=None, *, monthly=False):
    today = today or date.today()
    if monthly:
        year, month = divmod(today.year * 12 + today.month - 1 + offset, 12)
        first = date(year, month + 1, 1)
        last = first.replace(day=monthrange(first.year, first.month)[1])
        label = f"{first:%B %Y}"
    else:
        first = today + timedelta(weeks=offset)
        last = first + timedelta(days=6)
        label = f"{first:%b %d} – {last:%b %d, %Y}"
    # Resolve each midnight in the device time zone, including DST changes.
    window = TimeRange(datetime.combine(first, time.min).astimezone(),
                       datetime.combine(last + timedelta(days=1), time.min).astimezone())
    provider = GoogleCalendar(timeout=4, max_pages=5)
    data = {"calendarRange": label, "rows": []}
    try:
        entries = CalendarManager(provider).schedule(window).events
    except CalendarReconnect:
        return {**data, "calendarState": "reconnect", "message": "Connect or renew Google Calendar access."}
    except CalendarUnavailable:
        return {**data, "message": "Couldn’t load the agenda. Check the connection and try again."}
    if monthly:
        dates = [first + timedelta(days=index) for index in range(last.day)]
        counts = dict.fromkeys(dates, 0)
    for event in entries if monthly else entries[:100]:
        if event.all_day:
            start = event.when.start.astimezone(provider.zone).date()
            end = event.when.end.astimezone(provider.zone).date() - timedelta(days=1)
            timing = (f"{start:%a, %b %d} · All day" if start == end else
                      f"{start:%a, %b %d} – {end:%a, %b %d} · All day")
        else:
            start, end = event.when.start.astimezone(), event.when.end.astimezone()
            timing = f"{start:%a, %b %d · %I:%M %p} – {end:%I:%M %p}"
            if start.date() != end.date():
                timing = f"{start:%a, %b %d · %I:%M %p} – {end:%a, %b %d · %I:%M %p}"
            start = start.date()
            end = (event.when.end - timedelta(microseconds=1)).astimezone().date()
        row = {"title": event.title[:220] or "Untitled event", "timing": timing}
        if monthly:
            row["days"] = [day.isoformat() for day in dates if start <= day <= end]
            for day in dates:
                if start <= day <= end:
                    counts[day] += 1
        data["rows"].append(row)
    if monthly:
        data["monthDays"] = ([{"day": "", "date": "", "count": 0}] * first.weekday()
                             + [{"day": str(day.day), "date": day.isoformat(), "count": counts[day]}
                                for day in dates])
        data["selectedDate"] = (today if first <= today <= last else first).isoformat()
    message = "Showing the first 100 events." if not monthly and len(entries) > 100 else ""
    return {**data, "calendarState": "connected", "message": message}


class ToolsWorker(QObject):
    completed = Signal(int, object)

    def __init__(self, request):
        super().__init__()
        self._request = request
        self._weather = None
        self._weather_config = None

    @Slot(int, object)
    def run(self, revision, job):
        try:
            if job["op"] == "calendar":
                result = calendar_period(job["offset"], monthly=job["monthly"])
            elif job["op"] == "weather":
                result = self._forecast(job)
            else:
                result = self._reminders(job)
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
                OverflowError, RuntimeError, ZoneInfoNotFoundError, error):
            result = {"message": ("Couldn’t get a reliable forecast. Check the place and try again."
                                  if job["op"] == "weather" else
                                  "Couldn’t complete the request. Refresh to check the current state.")}
            if job["op"] == "reminder-list":
                result.update(rows=[], hasMore=False)
        self.completed.emit(revision, result)

    def _forecast(self, job):
        service = Weather.configured() if settings.get("tools", "mode") in _TOOLS_MODES else None
        if service is None:
            return {"forecast": "", "message": "Enable weather and local tools in Settings first."}
        config = (service.home, service.imperial, service.client.minutes)
        if config != self._weather_config:
            self._weather, self._weather_config = service, config
        try:
            location = job["location"].strip()
            parts = [part.strip() for part in location.split(",")]
            if len(parts) > 3:
                raise ValueError("Too many location fields.")
            if len(parts) == 2 and len(parts[1]) == 2:
                parts.insert(1, "")
            place = Place(*parts) if location else service.home
        except ValueError:
            return {"forecast": "", "message": "Enter a valid city, region, and country."}
        if not place:
            return {"forecast": "", "message": "Enter a city or set a home city in Settings."}
        result = self._weather.client.read(place, "now" if job["day"] == "today" else "daily")
        if result is None:
            return {"message": "No single city matched. Enter the city, state or region, and country."}
        data, age, stale = result
        display = desktop_forecast(data, service.imperial, job["day"])
        return {**display, "homeForecast": not location, "location": ", ".join(
            value for value in (place.city, place.region, place.country) if value),
            "message": f"Couldn’t refresh. Showing a forecast from {int(age // 60)} minutes ago." if stale else ""}

    def _reminders(self, job):
        offset = job["offset"]
        if job["op"] == "reminder-list":
            return {"rows": [], "hasMore": False, **self._request(job, timeout=.65)}
        result = self._request({key: value for key, value in job.items() if key != "offset"}, timeout=.65)
        if not result.get("changed"):
            return result
        try:
            rows = self._request({"op": "reminder-list", "offset": offset}, timeout=.65)
            if rows.get("rows") == [] and offset:
                offset -= 1
                rows = self._request({"op": "reminder-list", "offset": offset}, timeout=.65)
        except (OSError, ValueError, error):
            rows = {}
        return {**rows, **result, "offset": offset}


class DesktopTools(QObject):
    changed = Signal()
    requested = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._visible = False
        self._section = "calendar"
        self._busy = False
        self._revision = 0
        self._offset = 0
        self._monthly = False
        self._calendar_offsets = {False: 0, True: 0}
        self._weather_mode = "today"
        self._weather_location = ""
        self._data = {}
        self._auto_load = False
        self._account_action = ""
        self._account_revision = 0
        self._calendar_state = "unknown"
        self._account = QProcess(self)
        self._account.setStandardErrorFile(QProcess.nullDevice())
        self._account.finished.connect(self._account_finished)
        self._account.errorOccurred.connect(self._account_error)

    section = Property(str, lambda self: self._section, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    message = Property(str, lambda self: self._data.get("message", ""), notify=changed)
    rows = Property("QVariantList", lambda self: self._data.get("rows", []), notify=changed)
    calendarRange = Property(str, lambda self: self._data.get("calendarRange", ""), notify=changed)
    calendarState = Property(str, lambda self: self._calendar_state, notify=changed)
    offset = Property(int, lambda self: self._offset, notify=changed)
    hasMore = Property(bool, lambda self: self._data.get("hasMore", False), notify=changed)
    forecast = Property(str, lambda self: self._data.get("forecast", ""), notify=changed)
    weatherRows = Property("QVariantList", lambda self: self._data.get("weatherRows", []), notify=changed)
    weatherHero = Property("QVariantMap", lambda self: self._data.get("weatherHero", {}), notify=changed)
    homeForecast = Property(bool, lambda self: self._data.get("homeForecast", False), notify=changed)
    weatherMode = Property(str, lambda self: self._weather_mode, notify=changed)
    monthly = Property(bool, lambda self: self._monthly, notify=changed)
    monthDays = Property("QVariantList", lambda self: self._data.get("monthDays", []), notify=changed)
    selectedDate = Property(str, lambda self: self._data.get("selectedDate", ""), notify=changed)
    location = Property(str, lambda self: self._data.get("location", ""), notify=changed)

    @Slot(bool)
    def setVisible(self, visible):
        if visible != self._visible:
            self._visible = visible
            self._reset()

    @Slot(str)
    def selectSection(self, section):
        if section in ("calendar", "reminders", "weather") and section != self._section:
            self._section = section
            self._reset()

    def _reset(self):
        self._revision += 1
        self._offset = self._calendar_offsets[self._monthly] if self._section == "calendar" else 0
        self._data = {}
        self._auto_load = self._visible and self._section in ("reminders", "weather")
        self.changed.emit()
        self._auto_refresh()

    def _auto_refresh(self):
        if self._auto_load and not self._busy:
            self._auto_load = False
            if self._section == "weather":
                self.fetchWeather(self._weather_location, self._weather_mode)
            else:
                self.refresh()

    def _submit(self, job):
        self._revision += 1
        self._busy = True
        self._data["message"] = ""
        self.changed.emit()
        self.requested.emit(self._revision, job)

    @Slot()
    def refresh(self):
        if self._visible and not self._busy and self._section in ("calendar", "reminders"):
            op = "calendar" if self._section == "calendar" else "reminder-list"
            job = {"op": op, "offset": self._offset}
            if self._section == "calendar":
                job["monthly"] = self._monthly
            self._submit(job)

    @Slot(bool)
    def setMonthly(self, monthly):
        if self._visible and not self._busy and self._section == "calendar" and self._monthly != monthly:
            self._monthly = monthly
            self._offset = self._calendar_offsets[monthly]
            self._data = {}
            self.refresh()

    @Slot(str)
    def selectDate(self, day):
        if self._monthly and any(row["date"] == day for row in self.monthDays):
            self._data["selectedDate"] = day
            self.changed.emit()

    @Slot(int)
    def move(self, direction):
        if not self._visible or self._busy or direction not in (-1, 1):
            return
        target = self._offset + direction
        if ((self._section == "calendar" and -52 <= target <= 52)
                or (self._section == "reminders" and target >= 0
                    and (direction < 0 or self.hasMore))):
            self._offset = target
            if self._section == "calendar":
                self._calendar_offsets[self._monthly] = target
            self._data = {}
            self.refresh()

    @Slot(str, str, str)
    def addAlert(self, kind, label, when):
        if self._visible and not self._busy and self._section == "reminders":
            self._submit({"op": "reminder-add", "kind": kind, "label": label[:161], "when": when[:121],
                          "offset": self._offset})

    @Slot("QVariant", "QVariant")
    def cancelAlert(self, item_id, due):
        if self._visible and not self._busy and self._section == "reminders":
            self._submit({"op": "reminder-cancel", "id": item_id, "due": due, "offset": self._offset})

    @Slot(str, str)
    def fetchWeather(self, location, day):
        if self._visible and self._section == "weather" and day in ("today", "week"):
            self._weather_location, self._weather_mode = location[:196], day
            self._data = {}
            if self._busy:
                self._revision += 1
                self._auto_load = True
                self.changed.emit()
            else:
                self._submit({"op": "weather", "location": self._weather_location, "day": day})

    @Slot(str)
    def calendarAccount(self, action):
        if not self._visible or self._busy or self._section != "calendar" or action not in ("connect", "disconnect"):
            return
        self._busy = True
        self._account_action = action
        self._account_revision = self._revision
        self._data = {"message": "Finish authorization in your browser." if action == "connect" else "Disconnecting…"}
        self.changed.emit()
        self._account.start(sys.executable, ["-m", "somi.launch", "--calendar", action])

    def _account_finished(self, code, status):
        action, self._account_action = self._account_action, ""
        if not action:
            return
        message = bytes(self._account.readAllStandardOutput()).decode("utf-8", errors="replace").strip()
        if status == QProcess.ExitStatus.NormalExit and code == 0:
            self._calendar_state = "connected" if action == "connect" else "disconnected"
            self.update(self._account_revision, {"message": message})
        else:
            self.update(self._account_revision, {"message": "Calendar access couldn’t be updated. Check setup and retry."})

    def _account_error(self, failure):
        if failure == QProcess.ProcessError.FailedToStart:
            self._account_finished(1, QProcess.ExitStatus.CrashExit)

    def stop(self):
        if self._account.state() != QProcess.ProcessState.NotRunning:
            self._account.kill()
            self._account.waitForFinished(1000)

    @Slot(int, object)
    def update(self, revision, data):
        self._busy = False
        if self._visible and revision == self._revision:
            self._offset = data.get("offset", self._offset)
            self._calendar_state = data.get("calendarState", self._calendar_state)
            self._data.update(data)
        self.changed.emit()
        self._auto_refresh()
