"""Demand forecasting on a Google Trends style weekly series (pure Python, no numpy).

Method: Holt's linear trend (double exponential smoothing) with alpha/beta picked by
grid search on one-step-ahead error, plus an optional week-of-year seasonal index when
there are at least two years of history. It is deliberately simple and explainable:
the Demand Forecaster agent reports the numbers and the reasoning, not a black box.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, pstdev
from typing import Any


def _holt(series: list[float], alpha: float, beta: float) -> tuple[float, float, float]:
    level, trend = series[0], (series[1] - series[0]) if len(series) > 1 else 0.0
    sse = 0.0
    for x in series[1:]:
        pred = level + trend
        sse += (x - pred) ** 2
        new_level = alpha * x + (1 - alpha) * (level + trend)
        trend = beta * (new_level - level) + (1 - beta) * trend
        level = new_level
    return level, trend, sse


def _seasonal_index(dates: list[date], values: list[float]) -> dict[int, float] | None:
    if len(values) < 104:
        return None
    overall = mean(values) or 1.0
    buckets: dict[int, list[float]] = {}
    for d, v in zip(dates, values):
        buckets.setdefault(d.isocalendar()[1], []).append(v)
    idx = {wk: (mean(vs) / overall) for wk, vs in buckets.items() if vs}
    return idx if idx else None


def forecast_series(points: list[dict[str, Any]], horizon_weeks: int = 26) -> dict[str, Any]:
    """points: [{"date": "YYYY-MM-DD", "value": n}, ...] in date order."""
    if len(points) < 8:
        return {"error": "need at least 8 data points", "points": len(points)}
    dates = [date.fromisoformat(p["date"][:10]) for p in points]
    values = [float(p["value"]) for p in points]

    seasonal = _seasonal_index(dates, values)
    deseason = [v / (seasonal.get(d.isocalendar()[1], 1.0) or 1.0) for d, v in zip(dates, values)] if seasonal else values

    best = None
    for a in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        for b in (0.01, 0.05, 0.1, 0.2, 0.3):
            level, trend, sse = _holt(deseason, a, b)
            if best is None or sse < best[0]:
                best = (sse, a, b, level, trend)
    assert best is not None
    _, alpha, beta, level, trend = best

    step = (dates[-1] - dates[-2]) if len(dates) > 1 else timedelta(days=7)
    forecast = []
    for h in range(1, horizon_weeks + 1):
        d = dates[-1] + step * h
        v = level + trend * h
        if seasonal:
            v *= seasonal.get(d.isocalendar()[1], 1.0)
        forecast.append({"date": d.isoformat(), "value": round(max(0.0, min(100.0, v)), 1)})

    recent = values[-12:]
    nxt = [f["value"] for f in forecast[:12]]
    recent_avg, next_avg = mean(recent), mean(nxt)
    growth = (next_avg - recent_avg) / recent_avg if recent_avg else 0.0
    yoy = None
    if len(values) >= 64:
        last_year = values[-64:-52]
        if mean(last_year):
            yoy = round((mean(recent) - mean(last_year)) / mean(last_year), 3)
    volatility = pstdev(values[-52:]) / (mean(values[-52:]) or 1.0)

    if growth > 0.10:
        direction = "rising"
    elif growth < -0.10:
        direction = "declining"
    else:
        direction = "stable"

    peak_weeks = []
    if seasonal:
        peak_weeks = [wk for wk, _ in sorted(seasonal.items(), key=lambda kv: -kv[1])[:4]]

    return {
        "method": "holt_linear" + ("+weekly_seasonality" if seasonal else ""),
        "alpha": alpha,
        "beta": beta,
        "recent_12_avg": round(recent_avg, 1),
        "next_12_avg": round(next_avg, 1),
        "growth_next_12_vs_last_12": round(growth, 3),
        "yoy_change": yoy,
        "volatility": round(volatility, 3),
        "evergreen": volatility < 0.35 and recent_avg >= 20,
        "direction": direction,
        "peak_iso_weeks": peak_weeks,
        "forecast": forecast,
    }
