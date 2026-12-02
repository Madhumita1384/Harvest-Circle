"""Approximate coordinates of AGMARKNET markets (town/locality centroids, see ml/data/markets.json).
Used only to pick the nearest reference market for a farmer — not for navigation."""
import json
from functools import lru_cache

from ..config import PROJECT_DIR


@lru_cache
def _markets() -> dict:
    p = PROJECT_DIR / "ml" / "data" / "markets.json"
    if not p.exists():
        return {}
    return {k.strip().lower(): v for k, v in json.loads(p.read_text(encoding="utf-8")).items()}


def market_coords(market: str) -> dict | None:
    return _markets().get(market.strip().lower())
