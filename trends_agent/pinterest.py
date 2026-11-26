"""Pinterest Trends API client (GET /v5/trends/keywords/{region}/top/{trend_type})."""
from __future__ import annotations

import time

import requests

from .config import Settings

API = "https://api.pinterest.com/v5"


class PinterestError(RuntimeError):
    pass


def get_access_token(s: Settings) -> str:
    """Use a refresh token when available so the agent never goes stale; else the static token."""
    if s.pinterest_refresh_token and s.pinterest_app_id and s.pinterest_app_secret:
        r = requests.post(
            f"{API}/oauth/token",
            auth=(s.pinterest_app_id, s.pinterest_app_secret),
            data={"grant_type": "refresh_token", "refresh_token": s.pinterest_refresh_token},
            timeout=30,
        )
        if r.status_code != 200:
            raise PinterestError(f"Token refresh failed ({r.status_code}): {r.text[:300]}")
        return r.json()["access_token"]
    if s.pinterest_access_token:
        return s.pinterest_access_token
    raise PinterestError(
        "No Pinterest credentials. Set PINTEREST_ACCESS_TOKEN, or PINTEREST_APP_ID + "
        "PINTEREST_APP_SECRET + PINTEREST_REFRESH_TOKEN."
    )


def fetch_trends(token: str, region: str, trend_type: str, interest: str, limit: int = 50) -> list[dict]:
    params = {"interests": interest, "limit": limit}
    if region == "US":  # Pinterest only serves predicted_time_series for the US
        params["include_prediction"] = "true"
    url = f"{API}/trends/keywords/{region}/top/{trend_type}"
    for attempt in range(4):
        r = requests.get(url, headers={"Authorization": f"Bearer {token}"}, params=params, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 ** attempt * 5)
            continue
        if r.status_code != 200:
            raise PinterestError(f"{trend_type}/{interest}: HTTP {r.status_code}: {r.text[:300]}")
        return r.json().get("trends", [])
    raise PinterestError(f"{trend_type}/{interest}: gave up after retries ({r.status_code})")
