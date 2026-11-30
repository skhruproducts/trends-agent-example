"""The AI model turns the computed signals into a readable trend report with predictions."""
from __future__ import annotations

import json
import os
import warnings
from typing import List, Optional

from pydantic import BaseModel, Field

SYSTEM = """You are a fashion trend analyst covering Pinterest France for a team that plans \
products, content and campaigns. Each Monday you get computed signals from the Pinterest \
Trends API (region FR) for women's and men's fashion and write a short, decision-ready briefing.

How to read the data:
- wow / mom / yoy = Pinterest's week-, month-, year-over-year % change in search volume.
- qoq = last 13 weeks vs previous 13 weeks, computed from the weekly time series.
- forecast_change / forecast_peak_week = shape of Pinterest's own ~3-month predicted series \
(US only; absent for France).
- seasonal_outlook_next_8w = how interest in the coming 8 weeks compared with now, one year \
ago (from the keyword's own 52-week series). A strong seasonal prior, not a guarantee.
- ranks = position in Pinterest's growing / monthly / yearly / seasonal top-50 lists.
- vs_last_week = "new" (not in last week's lists) or "dropped_out_of_top_lists".
- Growth of 10001 means ">10000%", i.e. from a near-zero base: say "breakout", don't quote it.

Rules:
- Keywords are mostly French. Quote the keyword as-is and add a short English gloss in \
parentheses when it is not obvious (e.g. "veste en daim (suede jacket)").
- Group near-duplicate keywords into one trend (e.g. "robe longue fleurie" + "robe fleurie").
- Only cite numbers that appear in the data. Round percentages to whole numbers.
- Predictions: pick keywords likely to rise over the next 4-12 weeks, combining Pinterest's \
forecast (if present), the seasonal outlook, acceleration (wow strong relative to mom), seasonality and what you know about the \
French fashion calendar. Say why in one line and give a confidence (high/medium/low).
- If last week's predictions are provided, briefly say which ones played out.
- Be concise: each insight is one sentence. No filler."""


class TrendItem(BaseModel):
    keyword: str = Field(description="Keyword or grouped trend, French with English gloss if needed")
    stat: str = Field(description="Key number(s), e.g. '+85% WoW, +140% MoM'")
    insight: str = Field(description="One sentence: what it means / why it matters")


class Prediction(BaseModel):
    keyword: str
    horizon: str = Field(description="e.g. 'next 4-6 weeks', 'Q1 2027'")
    confidence: str = Field(description="high, medium or low")
    reason: str = Field(description="One sentence")


class CategoryReport(BaseModel):
    category: str
    summary: str = Field(description="2-3 sentences on the overall direction this week")
    rising: List[TrendItem] = Field(description="Top 5 rising this week")
    falling: List[TrendItem] = Field(description="Top 3-5 falling or cooling")
    monthly: List[TrendItem] = Field(description="Top 5 month-over-month movers")
    quarterly: List[TrendItem] = Field(description="Top 5 quarter-over-quarter movers / themes")
    predictions: List[Prediction] = Field(description="3-5 trends expected to rise")


class WeeklyReport(BaseModel):
    headline: str = Field(description="One punchy sentence for the whole week")
    categories: List[CategoryReport]
    predictions_check: Optional[str] = Field(
        default=None, description="Which of last week's predictions played out (omit on first run)"
    )


def _strip(signals: dict) -> dict:
    return {k: v for k, v in signals.items() if not k.startswith("_")}


def write_report(model: str, language: str, week_of: str, signals: dict[str, dict],
                 last_predictions: Optional[list] = None) -> WeeklyReport:
    import anthropic

    client = anthropic.Anthropic(api_key=os.environ["AI_API_KEY"])
    payload = {
        "week_of": week_of,
        "region": "France",
        "categories": {label: _strip(sig) for label, sig in signals.items()},
        "last_week_predictions": last_predictions,
    }
    prompt = (
        f"Write this week's briefing in {language}.\n\n"
        f"<signals>\n{json.dumps(payload, ensure_ascii=False)}\n</signals>"
    )

    # Server-side fallbacks: if the model declines, the API re-runs on a fallback model.
    # Older SDKs warn that output_format is deprecated but still need it to parse; silence it.
    warnings.filterwarnings("ignore", message=".*output_format.*deprecated", category=DeprecationWarning)
    response = client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_format=WeeklyReport,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"The AI model declined the request: {response.stop_details}")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise RuntimeError(f"Report incomplete (stop_reason={response.stop_reason})")
    return response.parsed_output
