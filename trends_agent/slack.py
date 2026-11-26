"""Format the report as Slack Block Kit and post it through an incoming webhook."""
from __future__ import annotations

import requests

from .analyst import WeeklyReport

CONF = {"high": "🟢", "medium": "🟡", "low": "⚪"}


def _section(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text[:2990]}}


def _items(title: str, items) -> dict:
    lines = [f"*{title}*"]
    for i in items:
        lines.append(f"• *{i.keyword}* — {i.stat}\n   _{i.insight}_")
    if len(lines) == 1:
        lines.append("_Nothing notable this week._")
    return _section("\n".join(lines))


def build_blocks(report: WeeklyReport, week_of: str, region: str = "France") -> list[dict]:
    blocks: list[dict] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"📌 Pinterest Fashion Trends · {region}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": f"Week of {week_of} · Source: Pinterest Trends API"}]},
        _section(f"*{report.headline}*"),
    ]
    if report.predictions_check:
        blocks.append({"type": "context", "elements": [
            {"type": "mrkdwn", "text": f"🔁 *Last week's calls:* {report.predictions_check[:2900]}"}]})

    for cat in report.categories:
        icon = "👗" if "women" in cat.category.lower() else "👔"
        blocks += [
            {"type": "divider"},
            _section(f"{icon} *{cat.category.upper()}*\n{cat.summary}"),
            _items("📈 Rising this week", cat.rising),
            _items("📉 Falling / cooling", cat.falling),
            _items("🗓️ Monthly movers", cat.monthly),
            _items("📊 Quarterly trends", cat.quarterly),
        ]
        preds = ["*🔮 Predicted to rise*"] + [
            f"• {CONF.get(p.confidence.lower(), '⚪')} *{p.keyword}* ({p.horizon}, {p.confidence}) — {p.reason}"
            for p in cat.predictions
        ]
        blocks.append(_section("\n".join(preds)))
    return blocks[:50]  # Slack limit


def post(webhook_url: str, report: WeeklyReport, week_of: str) -> None:
    body = {"text": f"Pinterest France fashion trends — week of {week_of}: {report.headline}",
            "blocks": build_blocks(report, week_of)}
    r = requests.post(webhook_url, json=body, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Slack webhook failed ({r.status_code}): {r.text[:300]}")


def post_error(webhook_url: str, message: str) -> None:
    requests.post(webhook_url, json={"text": f"⚠️ Pinterest trends agent failed: {message[:2500]}"}, timeout=30)
