"""Weekly snapshots, so each run can compare against last week (and check past predictions)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Optional


def load_previous(history_dir: Path, before: date) -> Optional[dict]:
    if not history_dir.exists():
        return None
    files = sorted(p for p in history_dir.glob("*.json") if p.stem < before.isoformat())
    if not files:
        return None
    return json.loads(files[-1].read_text())


def save(history_dir: Path, day: date, snapshot: dict) -> Path:
    history_dir.mkdir(parents=True, exist_ok=True)
    path = history_dir / f"{day.isoformat()}.json"
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1))
    return path
