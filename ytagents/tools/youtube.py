"""YouTube Data API v3 helpers for research and growth tracking.

Quota note: search costs 100 units, videos/channels lookups cost 1 unit each.
The free daily quota is 10,000 units, so about 90 searches a day with stats.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

API = "https://www.googleapis.com/youtube/v3"


class YouTubeError(RuntimeError):
    pass


def _get(endpoint: str, api_key: str, **params: Any) -> dict[str, Any]:
    if not api_key:
        raise YouTubeError("YOUTUBE_API_KEY is not set")
    r = requests.get(f"{API}/{endpoint}", params={**params, "key": api_key}, timeout=30)
    if r.status_code != 200:
        raise YouTubeError(f"YouTube API {endpoint} failed ({r.status_code}): {r.text[:300]}")
    return r.json()


def _iso_duration_seconds(iso: str) -> int:
    """PT1H2M3S -> 3723."""
    import re

    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def search_videos(
    api_key: str,
    query: str,
    *,
    published_within_days: int = 90,
    max_results: int = 25,
    region: str | None = None,
    order: str = "viewCount",
) -> list[dict[str, Any]]:
    """Search recent videos and return them enriched with stats and channel size."""
    after = datetime.now(timezone.utc) - timedelta(days=published_within_days)
    params: dict[str, Any] = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "order": order,
        "maxResults": min(max_results, 50),
        "publishedAfter": after.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if region:
        params["regionCode"] = region
    items = _get("search", api_key, **params).get("items", [])
    ids = [i["id"]["videoId"] for i in items if i.get("id", {}).get("videoId")]
    return video_details(api_key, ids)


def video_details(api_key: str, video_ids: list[str]) -> list[dict[str, Any]]:
    if not video_ids:
        return []
    out: list[dict[str, Any]] = []
    for start in range(0, len(video_ids), 50):
        chunk = video_ids[start : start + 50]
        data = _get("videos", api_key, part="snippet,statistics,contentDetails", id=",".join(chunk))
        out.extend(data.get("items", []))
    channels = channel_details(api_key, sorted({v["snippet"]["channelId"] for v in out}))
    subs = {c["id"]: c["subscribers"] for c in channels}
    now = datetime.now(timezone.utc)
    rows = []
    for v in out:
        sn, st = v["snippet"], v.get("statistics", {})
        published = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
        age_days = max((now - published).total_seconds() / 86400, 1.0)
        views = int(st.get("viewCount", 0))
        ch_subs = subs.get(sn["channelId"], 0)
        rows.append(
            {
                "video_id": v["id"],
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "title": sn["title"],
                "channel": sn["channelTitle"],
                "channel_id": sn["channelId"],
                "channel_subscribers": ch_subs,
                "published": sn["publishedAt"],
                "age_days": round(age_days, 1),
                "duration_s": _iso_duration_seconds(v.get("contentDetails", {}).get("duration", "")),
                "views": views,
                "likes": int(st.get("likeCount", 0)),
                "comments": int(st.get("commentCount", 0)),
                "views_per_day": round(views / age_days, 1),
                # > 1 means the video beat the channel's size: a sign of topic demand, not just audience
                "outlier_ratio": round(views / ch_subs, 2) if ch_subs else None,
                "tags": sn.get("tags", [])[:15],
            }
        )
    return rows


def channel_details(api_key: str, channel_ids: list[str]) -> list[dict[str, Any]]:
    rows = []
    for start in range(0, len(channel_ids), 50):
        chunk = channel_ids[start : start + 50]
        data = _get("channels", api_key, part="snippet,statistics", id=",".join(chunk))
        for c in data.get("items", []):
            st = c.get("statistics", {})
            rows.append(
                {
                    "id": c["id"],
                    "title": c["snippet"]["title"],
                    "subscribers": int(st.get("subscriberCount", 0)),
                    "views": int(st.get("viewCount", 0)),
                    "videos": int(st.get("videoCount", 0)),
                }
            )
    return rows


def channel_recent_videos(api_key: str, channel_id: str, max_results: int = 20) -> list[dict[str, Any]]:
    """Latest uploads for a channel (yours, for the Growth Analyst, or a competitor's)."""
    data = _get("channels", api_key, part="contentDetails", id=channel_id)
    items = data.get("items", [])
    if not items:
        raise YouTubeError(f"channel not found: {channel_id}")
    uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = _get("playlistItems", api_key, part="contentDetails", playlistId=uploads, maxResults=min(max_results, 50))
    ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
    return video_details(api_key, ids)


def summarize_competition(videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Numbers the Market Analyst and niche scorer use."""
    if not videos:
        return {"videos": 0}
    views = sorted(v["views"] for v in videos)
    vpd = sorted(v["views_per_day"] for v in videos)
    small = [v for v in videos if 0 < v["channel_subscribers"] < 50_000]
    outliers = [v for v in videos if (v["outlier_ratio"] or 0) >= 1.0]
    return {
        "videos": len(videos),
        "median_views": views[len(views) // 2],
        "median_views_per_day": vpd[len(vpd) // 2],
        "distinct_channels": len({v["channel_id"] for v in videos}),
        "small_channel_share": round(len(small) / len(videos), 2),
        "small_channel_hits": [
            {"title": v["title"], "channel": v["channel"], "views": v["views"], "subs": v["channel_subscribers"]}
            for v in sorted(small, key=lambda v: -v["views"])[:5]
        ],
        "outlier_count": len(outliers),
        "median_duration_min": round(sorted(v["duration_s"] for v in videos)[len(videos) // 2] / 60, 1),
    }
