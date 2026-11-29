"""Niche / topic scoring. Transparent weights so the Leader can explain every pick."""

from __future__ import annotations

from typing import Any

# Rough, conservative YouTube RPM bands (USD per 1,000 monetized views) by category.
# They vary a lot by audience country; treat them as relative, not promises.
RPM_BANDS = {
    "finance_security": (8.0, 18.0),
    "tech_education": (5.0, 12.0),
    "education": (4.0, 10.0),
    "health": (4.0, 10.0),
    "how_to": (3.0, 8.0),
    "entertainment": (1.5, 5.0),
    "gaming": (1.0, 4.0),
}

WEIGHTS = {"demand": 0.30, "competition_gap": 0.25, "monetization": 0.20, "production_fit": 0.15, "evergreen": 0.10}


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def score_topic(
    *,
    trend_level: float,
    trend_growth: float,
    median_views_per_day: float,
    small_channel_share: float,
    outlier_count: int,
    category: str,
    production_fit: float,
    volatility: float,
) -> dict[str, Any]:
    """All inputs come from the research tools except production_fit (0-1, the agent's judgment
    of how well a faceless, narrated explainer format suits the topic)."""
    demand = _clamp(0.5 * (trend_level / 60) + 0.3 * _clamp(0.5 + trend_growth) + 0.2 * _clamp(median_views_per_day / 2000))
    gap = _clamp(0.6 * small_channel_share + 0.4 * _clamp(outlier_count / 5))
    lo, hi = RPM_BANDS.get(category, (2.0, 6.0))
    monetization = _clamp(((lo + hi) / 2) / 13.0)
    evergreen = _clamp(1 - volatility)
    parts = {
        "demand": demand,
        "competition_gap": gap,
        "monetization": monetization,
        "production_fit": _clamp(production_fit),
        "evergreen": evergreen,
    }
    total = sum(parts[k] * w for k, w in WEIGHTS.items())
    return {
        "score": round(total * 100, 1),
        "parts": {k: round(v * 100, 1) for k, v in parts.items()},
        "weights": WEIGHTS,
        "rpm_band_usd": [lo, hi],
        "verdict": "go" if total >= 0.6 else "maybe" if total >= 0.45 else "skip",
    }
