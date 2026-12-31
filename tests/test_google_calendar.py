import base64
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx

from somi import credentials, launch
from somi.calendar import CalendarManager, CalendarUnavailable, TimeRange, google, oauth

APP = dict(client_id="example.apps.googleusercontent.com", client_secret="synthetic")
SAVED = json.dumps(dict(**APP, refresh_token="saved"))
PATH = Path("synthetic.json")
START = datetime(2026, 1, 1, tzinfo=UTC)
WINDOW = TimeRange(START, START + timedelta(days=1))


class OAuthTests(unittest.TestCase):
    def test_callback_state_denial_and_duplicate_parameters(self):
        self.assertIsNone(oauth._callback("/?state=other&code=bad", "ok"))
        self.assertIsNone(oauth._callback("/?state=ok&state=bad&code=bad", "ok"))
        self.assertEqual(oauth._callback("/?state=ok&error=access_denied", "ok"), "")
        self.assertEqual(oauth._callback("/?state=ok&code=a&code=b", "ok"), "")
        self.assertEqual(oauth._callback("/?state=ok&code=a%2Bb", "ok"), "a+b")

    def test_browser_uses_loopback_state_and_pkce(self):
        with patch.object(oauth, "HTTPServer") as server, patch.object(oauth.webbrowser, "open") as browser:
            listener = server.return_value.__enter__.return_value
            listener.server_port = 54321

            def callback():
                handler = server.call_args.args[1]
                query = parse_qs(urlsplit(browser.call_args.args[0]).query)
                request = unittest.mock.Mock(path="/?state=" + query["state"][0] + "&code=ok")
                handler.do_GET(request)

            listener.handle_request.side_effect = callback
            grant = oauth.authorize(APP["client_id"])
            self.assertEqual(server.call_args.args[0], ("127.0.0.1", 0))
            query = parse_qs(urlsplit(browser.call_args.args[0]).query)
            self.assertEqual(query["scope"], [oauth.SCOPE])
            self.assertEqual(query["redirect_uri"], ["http://127.0.0.1:54321/"])
            self.assertEqual(query["code_challenge_method"], ["S256"])
            digest = hashlib.sha256(grant["code_verifier"].encode()).digest()
            self.assertEqual(query["code_challenge"], [base64.urlsafe_b64encode(digest).decode().rstrip("=")])
            self.assertEqual(grant["code"], "ok")


class GoogleTests(unittest.TestCase):
    def setUp(self):
        self.read = self.enterContext(patch.object(credentials, "read", return_value=SAVED))
        self.save = self.enterContext(patch.object(credentials, "save"))
        self.forget = self.enterContext(patch.object(credentials, "forget"))
        self.requests = []
        self.pages = []
        self.token = {"access_token": "temporary", "scope": oauth.SCOPE}
        self.status = 200
        client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.enterContext(patch.object(google.httpx, "Client", return_value=client))

    def respond(self, request):
        self.requests.append(request)
        if str(request.url) == google.TOKEN:
            self.assertEqual(request.method, "POST")
            return httpx.Response(self.status, json=self.token)
        if str(request.url) == google.REVOKE:
            return httpx.Response(self.status)
        self.assertEqual(str(request.url).split("?")[0], google.EVENTS)
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.headers["Authorization"], "Bearer temporary")
        return httpx.Response(200, json=self.pages.pop(0))

    def test_connect_ignores_file_endpoints_and_saves_only_refresh_grant(self):
        self.token["refresh_token"] = "saved"
        self.pages.append({"timeZone": "UTC"})
        config = json.dumps({"installed": dict(**APP, token_uri="https://example.invalid")})
        grant = dict(grant_type="authorization_code", code="one-use")
        with patch.object(Path, "read_text", return_value=config), patch.object(oauth, "authorize", return_value=grant):
            self.assertIn("read-only", google.command("connect", PATH))
        self.assertEqual(json.loads(self.save.call_args.args[0]), json.loads(SAVED))
        self.assertEqual(self.save.call_args.kwargs, {"target": google.TARGET})
        self.assertNotEqual(google.TARGET, credentials.TARGET)
        self.assertEqual(self.requests[1].url.params["fields"], "timeZone")

    def test_status_no_saved_grant(self):
        self.read.return_value = ""
        self.assertIn("disconnected", google.command("status", PATH))
        self.assertFalse(self.requests)

    def test_status_refresh_rotation_without_exposing_secrets(self):
        self.token = dict(access_token="temporary", refresh_token="new-token")
        self.pages.append({"timeZone": "UTC"})
        result = google.command("status", PATH)
        self.assertNotIn("new-token", result)
        self.assertEqual(json.loads(self.save.call_args.args[0])["refresh_token"], "new-token")
        self.assertEqual(self.requests[1].url.params["fields"], "timeZone")

    def test_denied_consent_preserves_saved_grant(self):
        config = json.dumps({"installed": APP})
        with patch.object(Path, "read_text", return_value=config), \
                patch.object(oauth, "authorize", side_effect=CalendarUnavailable):
            with self.assertRaises(SystemExit):
                google.command("connect", PATH)
        self.save.assert_not_called()
        self.forget.assert_not_called()
        self.assertFalse(self.requests)

    def test_wrong_client_type_does_not_open_browser(self):
        with patch.object(Path, "read_text", return_value=json.dumps({"web": APP})), \
                patch.object(oauth, "authorize") as authorize:
            with self.assertRaisesRegex(SystemExit, "Desktop app"):
                google.command("connect", PATH)
        authorize.assert_not_called()

    def test_invalid_grant_is_sanitized(self):
        self.token = dict(error="invalid_grant", error_description="private")
        self.status = 400
        with self.assertRaisesRegex(SystemExit, "calendar connect") as error:
            google.command("status", PATH)
        self.assertNotIn("private", str(error.exception))
        self.save.assert_not_called()

    def test_missing_grant_stops_before_network_requests(self):
        self.read.return_value = None
        with self.assertRaises(google.Reconnect):
            CalendarManager(google.GoogleCalendar()).schedule(WINDOW)
        self.assertEqual(self.requests, [])

    def test_unexpected_scope_rejected(self):
        self.token["scope"] = "full-access"
        with self.assertRaises(SystemExit):
            google.command("status", PATH)
        self.assertEqual(len(self.requests), 1)

    def test_disconnect(self):
        self.assertIn("accepted", google.command("disconnect", PATH))
        self.forget.assert_called_once_with(target=google.TARGET)
        self.assertEqual(self.requests[0].content, b"token=saved")

    def test_failed_revocation_still_removes_local_grant(self):
        self.status = 503
        self.assertIn("locally", google.command("disconnect", PATH))
        self.forget.assert_called_once_with(target=google.TARGET)

    def test_expanded_pages(self):
        item = dict(id="a", start={"date": "2026-01-01"}, end={"date": "2026-01-02"})
        self.pages = [dict(timeZone="UTC", items=[], nextPageToken="next"),
                      dict(timeZone="UTC", items=[item])]
        schedule = CalendarManager(google.GoogleCalendar()).schedule(WINDOW)
        self.assertEqual(schedule.busy(), (WINDOW,))
        self.assertEqual(self.requests[1].url.params["singleEvents"], "true")
        self.assertEqual(self.requests[2].url.params["pageToken"], "next")
        self.assertNotIn("attendees", self.requests[1].url.params["fields"])
        self.read.assert_called_once_with(target=google.TARGET)

    def test_missing_items_is_not_free_time(self):
        self.pages = [dict(timeZone="UTC")]
        with self.assertRaises(CalendarUnavailable):
            google.GoogleCalendar().events(WINDOW)

    def test_availability_omits_titles_from_google_request(self):
        self.pages = [dict(timeZone="UTC", items=[])]
        self.assertEqual(google.GoogleCalendar(include_titles=False).events(WINDOW), ())
        self.assertNotIn("summary", self.requests[1].url.params["fields"])

    def test_repeated_page_token(self):
        self.pages = [dict(timeZone="UTC", items=[], nextPageToken="next")] * 2
        with self.assertRaises(CalendarUnavailable):
            google.GoogleCalendar().events(WINDOW)
        self.assertEqual(len(self.requests), 3)

    def test_launcher_exits_before_voice_setup(self):
        self.read.return_value = ""
        with patch.object(launch, "WINDOWS", True), patch("sys.argv", ["somi", "--calendar", "status"]), \
                patch.object(launch, "configure_key") as key, patch("builtins.print") as output:
            launch.main()
        key.assert_not_called()
        output.assert_called_once_with("Google Calendar is disconnected.")
