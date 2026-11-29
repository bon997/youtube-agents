"""Licensed stock footage and photos from Pexels and Pixabay, plus your local music library.

Downloads are always recorded in the project's license ledger.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import requests
import yaml

from .copyright import LicenseLedger, check_source_url


class StockError(RuntimeError):
    pass


def search_pexels_videos(api_key: str, query: str, per_page: int = 10, orientation: str = "landscape") -> list[dict[str, Any]]:
    if not api_key:
        raise StockError("PEXELS_API_KEY is not set")
    r = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": api_key},
        params={"query": query, "per_page": per_page, "orientation": orientation, "size": "medium"},
        timeout=30,
    )
    if r.status_code != 200:
        raise StockError(f"Pexels search failed ({r.status_code}): {r.text[:200]}")
    out = []
    for v in r.json().get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("width") and f.get("file_type") == "video/mp4"]
        # Prefer 1920 wide, else the largest at or under 2560
        files.sort(key=lambda f: (abs(f["width"] - 1920), -f["width"]))
        if not files:
            continue
        out.append(
            {
                "provider": "pexels",
                "kind": "video",
                "id": str(v["id"]),
                "page_url": v.get("url", ""),
                "download_url": files[0]["link"],
                "width": files[0]["width"],
                "height": files[0].get("height"),
                "duration_s": v.get("duration"),
                "author": (v.get("user") or {}).get("name", ""),
            }
        )
    return out


def search_pexels_photos(api_key: str, query: str, per_page: int = 10) -> list[dict[str, Any]]:
    if not api_key:
        raise StockError("PEXELS_API_KEY is not set")
    r = requests.get(
        "https://api.pexels.com/v1/search",
        headers={"Authorization": api_key},
        params={"query": query, "per_page": per_page, "orientation": "landscape"},
        timeout=30,
    )
    if r.status_code != 200:
        raise StockError(f"Pexels search failed ({r.status_code}): {r.text[:200]}")
    return [
        {
            "provider": "pexels",
            "kind": "photo",
            "id": str(p["id"]),
            "page_url": p.get("url", ""),
            "download_url": p["src"]["large2x"],
            "width": p.get("width"),
            "height": p.get("height"),
            "author": p.get("photographer", ""),
            "alt": p.get("alt", ""),
        }
        for p in r.json().get("photos", [])
    ]


def search_pixabay(api_key: str, query: str, kind: str = "video", per_page: int = 10) -> list[dict[str, Any]]:
    if not api_key:
        raise StockError("PIXABAY_API_KEY is not set")
    url = "https://pixabay.com/api/videos/" if kind == "video" else "https://pixabay.com/api/"
    r = requests.get(url, params={"key": api_key, "q": query, "per_page": max(3, per_page), "safesearch": "true"}, timeout=30)
    if r.status_code != 200:
        raise StockError(f"Pixabay search failed ({r.status_code}): {r.text[:200]}")
    out = []
    for h in r.json().get("hits", []):
        if kind == "video":
            vids = h.get("videos", {})
            best = vids.get("large") if vids.get("large", {}).get("url") else vids.get("medium", {})
            if not best or not best.get("url"):
                continue
            dl, w, hgt = best["url"], best.get("width"), best.get("height")
        else:
            dl, w, hgt = h.get("largeImageURL"), h.get("imageWidth"), h.get("imageHeight")
        out.append(
            {
                "provider": "pixabay",
                "kind": kind if kind == "video" else "photo",
                "id": str(h["id"]),
                "page_url": h.get("pageURL", ""),
                "download_url": dl,
                "width": w,
                "height": hgt,
                "duration_s": h.get("duration"),
                "author": h.get("user", ""),
            }
        )
    return out


def download_asset(item: dict[str, Any], project_root: Path, name: str | None = None) -> dict[str, Any]:
    """Download a search result into <project>/assets and record its license."""
    url = item["download_url"]
    verdict = check_source_url(url)
    if not verdict["allowed"]:
        raise StockError(f"blocked download: {verdict['reason']}")
    ext = ".mp4" if item["kind"] == "video" else ".jpg"
    fname = name or f"{item['provider']}-{item['kind']}-{item['id']}{ext}"
    rel = f"assets/{fname}"
    dest = Path(project_root) / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=120) as r:
        if r.status_code != 200:
            raise StockError(f"download failed ({r.status_code}) for {url}")
        with dest.open("wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    LicenseLedger(Path(project_root) / "licenses.jsonl").record(
        asset=rel,
        source=item["provider"],
        license=item["provider"],
        url=item.get("page_url") or url,
        author=item.get("author", ""),
        title=item.get("alt", "") or f"{item['provider']} {item['kind']} {item['id']}",
    )
    return {"asset": rel, "bytes": dest.stat().st_size}


def music_library(library_dir: Path) -> list[dict[str, Any]]:
    manifest = Path(library_dir) / "library.yaml"
    if not manifest.exists():
        return []
    tracks = (yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}).get("tracks") or []
    out = []
    for t in tracks:
        f = Path(library_dir) / t["file"]
        out.append({**t, "path": str(f), "present": f.exists()})
    return out


def use_music_track(track: dict[str, Any], project_root: Path) -> dict[str, Any]:
    """Copy a library track into the project and record its license."""
    import shutil

    src = Path(track["path"])
    if not src.exists():
        raise StockError(f"music file missing: {src}")
    rel = f"assets/music-{src.name}"
    shutil.copy2(src, Path(project_root) / rel)
    LicenseLedger(Path(project_root) / "licenses.jsonl").record(
        asset=rel,
        source="local_library",
        license=track.get("license", "youtube_audio_library"),
        url=track.get("url", ""),
        author=track.get("artist", ""),
        title=track.get("title", src.stem),
        attribution_required=track.get("attribution_required"),
    )
    return {"asset": rel}
