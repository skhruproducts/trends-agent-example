"""Synthetic Pinterest-shaped data so the pipeline can be tested without API access."""
from __future__ import annotations

import math
import random
from datetime import date, timedelta

WOMEN = ["robe longue fleurie", "veste en daim", "jupe midi satinée", "ballerines mary jane",
         "pull col roulé", "trench beige", "sac baguette", "manteau long laine", "jean baggy",
         "tenue de soirée noël", "bottes cavalières", "chemise oversize", "look parisienne chic",
         "boho chic", "robe pull", "tenue mariage invitée", "cardigan court", "pantalon large"]
MEN = ["veste chore", "look old money homme", "chino beige", "pull camionneur", "surchemise",
       "baskets blanches homme", "manteau croisé homme", "tenue gorpcore", "jean droit brut",
       "costume lin", "doudoune sans manches", "polo maille", "tenue mariage homme", "bob homme"]


def _ts(rng: random.Random, today: date, slope: float, season: float, weeks: int, forward=False):
    out = {}
    for i in range(weeks):
        d = today + timedelta(weeks=i + 1) if forward else today - timedelta(weeks=weeks - 1 - i)
        x = i / weeks
        v = 40 + slope * 40 * x + season * 25 * math.sin(2 * math.pi * (d.timetuple().tm_yday / 365))
        out[d.isoformat()] = max(1, min(100, int(v + rng.uniform(-5, 5))))
    return out


def sample_trends(interest: str, trend_type: str, today: date, seed: int = 0) -> list[dict]:
    rng = random.Random(f"{interest}{trend_type}{today}{seed}")
    pool = WOMEN if interest == "womens_fashion" else MEN
    picks = rng.sample(pool, k=min(len(pool), 12))
    out = []
    for kw in picks:
        slope = rng.uniform(-1, 1.5)
        out.append({
            "keyword": kw,
            "pct_growth_wow": int(slope * 60 + rng.uniform(-20, 20)),
            "pct_growth_mom": int(slope * 120 + rng.uniform(-30, 30)),
            "pct_growth_yoy": int(slope * 200 + rng.uniform(-50, 50)),
            "time_series": _ts(rng, today, slope, rng.uniform(0, 1), 52),
            "predicted_time_series": _ts(rng, today, rng.uniform(-1, 1.5), 0.3, 12, forward=True),
        })
    return out
