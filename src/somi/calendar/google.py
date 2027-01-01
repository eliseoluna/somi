"""Google Calendar's primary calendar, read-only. No persistent event cache."""

from datetime import timedelta
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from somi import credentials

from . import oauth
from .google_mapping import parse_event
from .models import Event, TimeRange
from .provider import CalendarReconnect as Reconnect
from .provider import CalendarUnavailable

TARGET = "Somi/GoogleCalendar/primary"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
EVENTS = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
FIELDS = "timeZone,nextPageToken,items(id,summary,start,end,recurringEventId,status,transparency)"


def _required(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise CalendarUnavailable()
    return value


def _client(data):
    client_id = _required(data, "client_id")
    if not client_id.endswith(".apps.googleusercontent.com"):
        raise CalendarUnavailable()
    return dict(client_id=client_id, client_secret=_required(data, "client_secret"))


def _load():
    raw = credentials.read(target=TARGET)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return dict(**_client(data), refresh_token=_required(data, "refresh_token"))
    except (ValueError, CalendarUnavailable):
        raise Reconnect() from None


def _exchange(client, data):
    response = client.post(TOKEN, data=data)
    if response.status_code == 400 and _required(response.json(), "error") == "invalid_grant":
        raise Reconnect()
    response.raise_for_status()
    result = response.json()
    access = _required(result, "access_token")
    # A refresh response may omit an unchanged scope.
    initial = data["grant_type"] == "authorization_code"
    if result.get("scope", None if initial else oauth.SCOPE) != oauth.SCOPE:
        raise CalendarUnavailable()
    if "refresh_token" in result or initial:
        saved = dict(**_client(data), refresh_token=_required(result, "refresh_token"))
        credentials.save(json.dumps(saved), target=TARGET)
    return {"Authorization": f"Bearer {access}"}


def _headers(client, saved):
    if not saved:
        raise Reconnect()
    return _exchange(client, dict(**saved, grant_type="refresh_token"))


def _page(client, headers, params):
    response = client.get(EVENTS, headers=headers, params=params)
    response.raise_for_status()
    page = response.json()
    if not isinstance(page, dict) or "error" in page:
        raise CalendarUnavailable()
    return page


class GoogleCalendar:
    def __init__(self, *, include_titles: bool = True, timeout=10, max_pages=None):
        self.fields = FIELDS if include_titles else FIELDS.replace("summary,", "")
        self.timeout = timeout
        self.max_pages = max_pages
        self.zone = None

    def events(self, window: TimeRange) -> tuple[Event, ...]:
        # The API ignores fractional seconds. Round outwards, then filter locally.
        end = window.end
        if end.microsecond:
            end += timedelta(microseconds=1000000 - end.microsecond)
        params = dict(timeMin=window.start.replace(microsecond=0).isoformat(),
                      timeMax=end.isoformat(), singleEvents="true", fields=self.fields)
        events = []
        seen = set()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                headers = _headers(client, _load())
                while True:
                    page = _page(client, headers, params)
                    zone = ZoneInfo(_required(page, "timeZone"))
                    if not isinstance(page.get("items"), list):
                        raise CalendarUnavailable()
                    for item in page["items"]:
                        event = parse_event(item, zone)
                        if event and event.when.overlaps(window):
                            events.append(event)
                    if "nextPageToken" not in page:
                        self.zone = zone
                        return tuple(events)
                    token = _required(page, "nextPageToken")
                    if token in seen or (self.max_pages is not None and len(seen) + 1 >= self.max_pages):
                        raise CalendarUnavailable()
                    seen.add(token)
                    params["pageToken"] = token
        except Reconnect:
            raise Reconnect() from None
        except Exception:
            raise CalendarUnavailable() from None


def _disconnect(client):
    try:
        saved = _load()
    except Reconnect:
        saved = None
    credentials.forget(target=TARGET)
    if saved:
        try:
            if client.post(REVOKE, data={"token": saved["refresh_token"]}).is_success:
                return "Disconnected. Google accepted the revocation request."
        except httpx.HTTPError:
            pass
    return ("Disconnected locally. Verify or remove Somi access at "
            "https://myaccount.google.com/connections")


def _manage(action: str, path: Path) -> str:
    """Explicit user commands only. Keep provider bodies and secrets out of errors."""
    with httpx.Client(timeout=10) as client:
        if action == "disconnect":
            return _disconnect(client)
        if action == "connect":
            try:
                config = json.loads(path.read_text(encoding="utf-8-sig"))
                app = _client(config["installed"])
            except (OSError, ValueError, TypeError, KeyError, CalendarUnavailable):
                raise SystemExit(f"Provide a Google Desktop app client JSON at {path}") from None
            # Ignore endpoints supplied by the file. Only contact Google.
            headers = _exchange(client, dict(**app, **oauth.authorize(app["client_id"])))
        elif action == "status":
            saved = _load()
            if not saved:
                return "Google Calendar is disconnected."
            headers = _headers(client, saved)
        else:
            raise ValueError("Invalid calendar action.")
        page = _page(client, headers, {"maxResults": 1, "fields": "timeZone"})
        _required(page, "timeZone")
        return "Google Calendar connected (primary, read-only)."


def command(action: str, path: Path) -> str:
    try:
        return _manage(action, path)
    except Reconnect:
        raise SystemExit("Google authorization expired or invalid. Run --calendar connect.") from None
    except credentials.StorageError:
        raise
    except (OSError, ValueError, httpx.HTTPError, CalendarUnavailable):
        raise SystemExit("Could not verify Google Calendar access. Check consent, network "
                         "and Calendar API setup, then retry.") from None
