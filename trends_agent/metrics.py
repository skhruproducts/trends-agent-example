"""Turn raw Pinterest trend lists into rising / falling / monthly / quarterly / forecast signals."""
from __future__ import annotations

from datetime import date
from statistics import mean
from typing import Optional

TOP_N = 12


def _series(ts: Optional[dict]) -> list[tuple[date, float]]:
    """time_series comes as {"2026-01-04": 57, ...}; return it sorted by date."""
    out = []
    for k, v in (ts or {}).items():
        try:
            out.append((date.fromisoformat(k), float(v)))
        except (ValueError, TypeError):
            continue
    return sorted(out)


def _pct(new: float, old: float) -> Optional[float]:
    if old <= 0:
        return None
    return round((new / old - 1) * 100, 1)


def quarter_change(ts: Optional[dict]) -> Optional[float]:
    """Last 13 weeks vs the 13 weeks before (quarter-over-quarter, from the weekly history)."""
    vals = [v for _, v in _series(ts)]
    if len(vals) < 26:
        return None
    return _pct(mean(vals[-13:]), mean(vals[-26:-13]))


def forecast(pred: Optional[dict]) -> tuple[Optional[float], Optional[str]]:
    """Shape of Pinterest's own ~3-month forecast: change start->end, and the week it peaks."""
    s = _series(pred)
    if len(s) < 6:
        return None, None
    vals = [v for _, v in s]
    change = _pct(mean(vals[-4:]), mean(vals[:4]))
    peak = max(s, key=lambda x: x[1])[0].isoformat()
    return change, peak


def seasonal_outlook(ts: Optional[dict]) -> Optional[float]:
    """For regions without Pinterest forecasts: the 52-week series ends today, so its first
    8 points are the *coming* 8 weeks one year ago. Compare them with the last 4 weeks."""
    vals = [v for _, v in _series(ts)]
    if len(vals) < 48:
        return None
    return _pct(mean(vals[:8]), mean(vals[-4:]))


def merge_keywords(by_type: dict[str, list[dict]]) -> dict[str, dict]:
    """One record per keyword across the growing / monthly / yearly / seasonal lists."""
    merged: dict[str, dict] = {}
    for trend_type, trends in by_type.items():
        for rank, t in enumerate(trends, start=1):
            kw = t.get("keyword", "").strip().lower()
            if not kw:
                continue
            rec = merged.setdefault(kw, {"keyword": kw, "ranks": {}})
            rec["ranks"][trend_type] = rank
            for f in ("pct_growth_wow", "pct_growth_mom", "pct_growth_yoy"):
                if t.get(f) is not None:
                    rec[f.replace("pct_growth_", "")] = t[f]
            if "qoq" not in rec and t.get("time_series"):
                rec["qoq"] = quarter_change(t["time_series"])
                rec["seasonal_outlook_next_8w"] = seasonal_outlook(t["time_series"])
            if "forecast_change" not in rec and t.get("predicted_time_series"):
                rec["forecast_change"], rec["forecast_peak_week"] = forecast(t["predicted_time_series"])
    return merged


def _top(recs: list[dict], key: str, reverse: bool = True, positive: Optional[bool] = None) -> list[dict]:
    rows = [r for r in recs if r.get(key) is not None]
    if positive is True:
        rows = [r for r in rows if r[key] > 0]
    elif positive is False:
        rows = [r for r in rows if r[key] < 0]
    return sorted(rows, key=lambda r: r[key], reverse=reverse)[:TOP_N]


def analyse_category(by_type: dict[str, list[dict]], previous: Optional[dict]) -> dict:
    """previous = last week's merged keyword dict for this category (or None on first run)."""
    kws = merge_keywords(by_type)
    prev = previous or {}

    for kw, rec in kws.items():
        p = prev.get(kw)
        if p is None:
            rec["vs_last_week"] = "new" if prev else None
        else:
            old, cur = p.get("ranks", {}).get("growing"), rec["ranks"].get("growing")
            if old and cur:
                rec["growing_rank_change"] = old - cur  # positive = climbed

    recs = list(kws.values())

    # Falling: negative momentum now, or keywords that dropped out of the top lists since last week.
    falling = _top(recs, "wow", reverse=False, positive=False)
    dropped = []
    for kw, p in prev.items():
        if kw not in kws and ("growing" in p.get("ranks", {}) or "monthly" in p.get("ranks", {})):
            dropped.append({**p, "vs_last_week": "dropped_out_of_top_lists"})
    dropped.sort(key=lambda r: min(r.get("ranks", {}).values() or [99]))

    seasonal = [r for r in recs if "seasonal" in r["ranks"]]
    seasonal.sort(key=lambda r: r["ranks"]["seasonal"])

    return {
        "keywords_tracked": len(recs),
        "rising_this_week": _top(recs, "wow", positive=True),
        "falling_this_week": falling,
        "dropped_out_since_last_week": dropped[:TOP_N],
        "monthly_leaders_mom": _top(recs, "mom"),
        "monthly_decliners_mom": _top(recs, "mom", reverse=False, positive=False),
        "quarterly_leaders_qoq": _top(recs, "qoq"),
        "quarterly_decliners_qoq": _top(recs, "qoq", reverse=False, positive=False),
        "yearly_yoy_leaders": _top(recs, "yoy"),
        "forecast_rising_next_3_months": _top(recs, "forecast_change", positive=True),
        "seasonal_outlook_rising_next_8w": _top(recs, "seasonal_outlook_next_8w", positive=True),
        "seasonal_picking_up": seasonal[:TOP_N],
        "top_volume_this_month": sorted(
            [r for r in recs if "monthly" in r["ranks"]], key=lambda r: r["ranks"]["monthly"]
        )[:TOP_N],
        "_all": kws,  # stored in history, stripped before sending to the AI model
    }
