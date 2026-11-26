"""Settings, read from environment variables (or a local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # optional: load .env when running locally
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent

# Pinterest Trends API "interests" filter -> label used in the report
CATEGORIES = {
    "womens_fashion": "Women's fashion",
    "mens_fashion": "Men's fashion",
}

# growing  = strongest upward growth over the last quarter
# monthly  = highest search volume in the last month
# yearly   = highest search volume in the last year
# seasonal = recurring seasonal keywords picking up this month
TREND_TYPES = ["growing", "monthly", "yearly", "seasonal"]


@dataclass
class Settings:
    region: str = os.getenv("PINTEREST_REGION", "FR")
    limit: int = int(os.getenv("PINTEREST_LIMIT", "50"))

    # Pinterest auth: either a ready access token, or app credentials + refresh
    # token (recommended: access tokens expire after 30 days, refresh tokens last a year).
    pinterest_access_token: str = os.getenv("PINTEREST_ACCESS_TOKEN", "")
    pinterest_app_id: str = os.getenv("PINTEREST_APP_ID", "")
    pinterest_app_secret: str = os.getenv("PINTEREST_APP_SECRET", "")
    pinterest_refresh_token: str = os.getenv("PINTEREST_REFRESH_TOKEN", "")

    slack_webhook_url: str = os.getenv("SLACK_WEBHOOK_URL", "")
    claude_model: str = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
    report_language: str = os.getenv("REPORT_LANGUAGE", "English")

    history_dir: Path = field(
        default_factory=lambda: Path(os.getenv("HISTORY_DIR", str(ROOT / "data" / "history")))
    )
