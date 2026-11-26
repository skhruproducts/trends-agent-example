"""Weekly run: fetch Pinterest FR fashion trends -> compute signals -> Claude report -> Slack.

    python -m trends_agent.main                 # real run, posts to Slack
    python -m trends_agent.main --dry-run       # print the Slack payload instead of posting
    python -m trends_agent.main --sample        # synthetic data, no Pinterest token needed
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import date

from . import history, metrics, slack
from .config import CATEGORIES, TREND_TYPES, Settings


def collect(s: Settings, use_sample: bool, today: date) -> dict[str, dict[str, list]]:
    if use_sample:
        from .sample import sample_trends

        return {i: {t: sample_trends(i, t, today) for t in TREND_TYPES} for i in CATEGORIES}

    from .pinterest import fetch_trends, get_access_token

    token = get_access_token(s)
    return {i: {t: fetch_trends(token, s.region, t, i, s.limit) for t in TREND_TYPES} for i in CATEGORIES}


def run(args) -> int:
    s = Settings()
    today = date.fromisoformat(args.date) if args.date else date.today()
    week_of = today.isoformat()

    raw = collect(s, args.sample, today)
    prev = history.load_previous(s.history_dir, today)

    signals = {}
    for interest, label in CATEGORIES.items():
        prev_kws = (prev or {}).get("categories", {}).get(interest, {}).get("keywords")
        signals[label] = metrics.analyse_category(raw[interest], prev_kws)
        print(f"{label}: {signals[label]['keywords_tracked']} keywords", file=sys.stderr)

    from .analyst import write_report

    report = write_report(
        s.claude_model, s.report_language, week_of, signals,
        last_predictions=(prev or {}).get("predictions"),
    )

    if not args.no_save:
        snap = {
            "date": week_of,
            "sample_data": args.sample,
            "categories": {i: {"keywords": signals[l]["_all"]} for i, l in CATEGORIES.items()},
            "predictions": [p.model_dump() | {"category": c.category}
                            for c in report.categories for p in c.predictions],
            "report": report.model_dump(),
        }
        print(f"Saved {history.save(s.history_dir, today, snap)}", file=sys.stderr)

    if args.dry_run or not s.slack_webhook_url:
        if not s.slack_webhook_url and not args.dry_run:
            print("SLACK_WEBHOOK_URL not set — printing instead of posting.", file=sys.stderr)
        print(json.dumps({"blocks": slack.build_blocks(report, week_of)}, ensure_ascii=False, indent=1))
    else:
        slack.post(s.slack_webhook_url, report, week_of)
        print("Posted to Slack.", file=sys.stderr)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dry-run", action="store_true", help="print the Slack message, don't post")
    p.add_argument("--sample", action="store_true", help="use synthetic data instead of the Pinterest API")
    p.add_argument("--no-save", action="store_true", help="don't write this week's snapshot to history")
    p.add_argument("--date", help="override today's date (YYYY-MM-DD), for testing")
    args = p.parse_args()
    try:
        return run(args)
    except Exception as e:  # tell Slack the run failed, so a silent Monday never goes unnoticed
        traceback.print_exc()
        url = Settings().slack_webhook_url
        if url and not args.dry_run:
            slack.post_error(url, f"{type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
