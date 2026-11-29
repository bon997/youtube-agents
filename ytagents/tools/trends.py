"""Google Trends via pytrends (unofficial; Google rate-limits it, so calls are few and cached)."""

from __future__ import annotations

from typing import Any


class TrendsError(RuntimeError):
    pass


def _client():
    try:
        from pytrends.request import TrendReq
    except ImportError as e:  # pragma: no cover
        raise TrendsError("pytrends is not installed") from e
    return TrendReq(hl="en-US", tz=0, timeout=(10, 30), retries=2, backoff_factor=0.5)


def interest_over_time(keywords: list[str], timeframe: str = "today 5-y", geo: str = "") -> dict[str, list[dict[str, Any]]]:
    """Weekly (or monthly) interest 0-100 per keyword. Up to 5 keywords per call."""
    if not keywords:
        return {}
    try:
        py = _client()
        py.build_payload(keywords[:5], timeframe=timeframe, geo=geo)
        df = py.interest_over_time()
    except Exception as e:  # pytrends raises many types, including 429s
        raise TrendsError(f"Google Trends request failed: {e}") from e
    if df is None or df.empty:
        return {k: [] for k in keywords[:5]}
    out: dict[str, list[dict[str, Any]]] = {}
    for k in keywords[:5]:
        if k in df.columns:
            out[k] = [{"date": idx.strftime("%Y-%m-%d"), "value": int(v)} for idx, v in df[k].items()]
    return out


def related_queries(keyword: str, timeframe: str = "today 12-m", geo: str = "") -> dict[str, list[dict[str, Any]]]:
    """Top and rising related searches: good sources of video ideas."""
    try:
        py = _client()
        py.build_payload([keyword], timeframe=timeframe, geo=geo)
        data = py.related_queries().get(keyword, {}) or {}
    except Exception as e:
        raise TrendsError(f"Google Trends request failed: {e}") from e
    result = {}
    for kind in ("top", "rising"):
        df = data.get(kind)
        result[kind] = [] if df is None else df.head(15).to_dict(orient="records")
    return result
