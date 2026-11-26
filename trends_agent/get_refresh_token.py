"""One-time helper: sign in to Pinterest in your browser and save a refresh token to .env.

    python -m trends_agent.get_refresh_token

Before running, add this redirect URI in your Pinterest app settings
(developers.pinterest.com -> My apps -> your app -> Redirect URIs):

    http://localhost:8085/callback
"""
from __future__ import annotations

import http.server
import re
import secrets
import urllib.parse
import webbrowser

import requests

from .config import ROOT, Settings

REDIRECT = "http://localhost:8085/callback"
SCOPES = "user_accounts:read"
ENV = ROOT / ".env"


def _set_env(key: str, value: str) -> None:
    text = ENV.read_text() if ENV.exists() else ""
    line = f"{key}={value}"
    if re.search(rf"^{key}=.*$", text, flags=re.M):
        text = re.sub(rf"^{key}=.*$", line, text, flags=re.M)
    else:
        text += f"\n{line}\n"
    ENV.write_text(text)
    ENV.chmod(0o600)


def main() -> None:
    s = Settings()
    if not (s.pinterest_app_id and s.pinterest_app_secret):
        raise SystemExit("Set PINTEREST_APP_ID and PINTEREST_APP_SECRET in .env first.")

    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ok = q.get("state", [""])[0] == state and "code" in q
            result["code"] = q["code"][0] if ok else None
            result["error"] = None if ok else q.get("error_description", q.get("error", ["state mismatch"]))[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Done. You can close this tab." if ok else f"Failed: {result['error']}"
            self.wfile.write(f"<h2>{msg}</h2>".encode())

        def log_message(self, *a):
            pass

    url = "https://www.pinterest.com/oauth/?" + urllib.parse.urlencode({
        "client_id": s.pinterest_app_id, "redirect_uri": REDIRECT,
        "response_type": "code", "scope": SCOPES, "state": state,
    })
    print(f"Opening Pinterest sign-in. If the browser doesn't open, visit:\n{url}\n")
    webbrowser.open(url)
    with http.server.HTTPServer(("localhost", 8085), Handler) as srv:
        srv.handle_request()

    if not result.get("code"):
        raise SystemExit(f"Authorization failed: {result.get('error')}")

    r = requests.post(
        "https://api.pinterest.com/v5/oauth/token",
        auth=(s.pinterest_app_id, s.pinterest_app_secret),
        data={"grant_type": "authorization_code", "code": result["code"], "redirect_uri": REDIRECT},
        timeout=30,
    )
    if r.status_code != 200:
        raise SystemExit(f"Token exchange failed ({r.status_code}): {r.text[:300]}")
    tok = r.json()
    _set_env("PINTEREST_REFRESH_TOKEN", tok["refresh_token"])
    days = tok.get("refresh_token_expires_in", 0) // 86400
    print(f"Saved PINTEREST_REFRESH_TOKEN to .env (valid ~{days} days). Scopes: {tok.get('scope')}")


if __name__ == "__main__":
    main()
