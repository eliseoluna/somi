"""Interactive Google Desktop OAuth. Never log callback URLs or token bodies."""

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from .provider import CalendarUnavailable

SCOPE = "https://www.googleapis.com/auth/calendar.events.owned.readonly"
AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"


def _callback(path: str, state: str) -> str | None:
    """Ignore unrelated browser requests. An empty code signals denial."""
    try:
        url = urlsplit(path)
        params = parse_qs(url.query, keep_blank_values=True, max_num_fields=20)
    except ValueError:
        return None
    if url.path != "/" or params.get("state") != [state]:
        return None
    codes = params.get("code", [])
    return codes[0] if len(codes) == 1 and "error" not in params else ""


def authorize(client_id: str) -> dict[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(32)
    code = None

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *args):
            pass

        def do_GET(self):
            nonlocal code
            code = _callback(self.path, state)
            self.send_response(200 if code else 400)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"Return to Somi to check the connection.")

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/"
        query = urlencode(dict(client_id=client_id, redirect_uri=redirect,
                               response_type="code", scope=SCOPE, access_type="offline",
                               prompt="consent", state=state, code_challenge=challenge,
                               code_challenge_method="S256"))
        if not webbrowser.open(f"{AUTHORIZE}?{query}"):
            raise CalendarUnavailable()
        deadline = time.monotonic() + 180
        while code is None and time.monotonic() < deadline:
            server.timeout = 1
            server.handle_request()
    if not code:
        raise CalendarUnavailable()
    return dict(grant_type="authorization_code", code=code,
                code_verifier=verifier, redirect_uri=redirect)
