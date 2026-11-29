"""The tools the agents can call, exposed as an in-process MCP server ("yt").

Every tool works inside one video project folder, so agents cannot touch anything else.
Tool names seen by Claude are mcp__yt__<name>.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from claude_agent_sdk import create_sdk_mcp_server, tool

from .config import REPO_ROOT, Settings
from .tools import copyright as guard
from .tools import forecast, graphics, scoring, stock, trends, tts, youtube
from .tools.render import render
from .tools.script_parser import parse_script
from .workspace import Project, slugify

SERVER = "yt"


def _ok(data: Any) -> dict[str, Any]:
    text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False, default=str)
    return {"content": [{"type": "text", "text": text[:60_000]}]}


def _err(msg: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": f"ERROR: {msg}"}], "is_error": True}


def _safe(fn):
    async def wrapper(args):
        try:
            return await fn(args)
        except Exception as e:  # report tool failures to the agent instead of crashing the run
            return _err(f"{type(e).__name__}: {e}")

    return wrapper


def build_tools(settings: Settings, project: Project) -> list:
    root = project.root
    ledger = guard.LicenseLedger(root / "licenses.jsonl")
    stock_cache_rel = "research/stock-cache.json"

    # ---------- project files ----------
    @tool("save_file", "Save a text file inside the video project (e.g. research/report.md, script.md, scenes.json).", {"path": str, "content": str})
    @_safe
    async def save_file(a):
        p = project.write_text(a["path"], a["content"])
        return _ok(f"saved {p.relative_to(root)} ({len(a['content'])} chars)")

    @tool("read_file", "Read a text file from the video project.", {"path": str})
    @_safe
    async def read_file(a):
        return _ok(project.read_text(a["path"]))

    @tool("list_files", "List every file in the video project.", {})
    @_safe
    async def list_files(a):
        return _ok(project.listing())

    @tool("channel_profile", "The channel's profile: audience, tone, format, style and compliance rules.", {})
    @_safe
    async def channel_profile(a):
        return _ok(settings.channel())

    # ---------- research ----------
    @tool(
        "youtube_search",
        "Search recent YouTube videos for a query and return views, views/day, channel size and outlier ratio, plus a competition summary. Costs ~100 quota units.",
        {"query": str, "published_within_days": int, "max_results": int, "region": str},
    )
    @_safe
    async def youtube_search(a):
        vids = youtube.search_videos(
            settings.youtube_api_key, a["query"],
            published_within_days=a.get("published_within_days") or 90,
            max_results=a.get("max_results") or 25,
            region=a.get("region") or None,
        )
        summary = youtube.summarize_competition(vids)
        project.write_json(f"research/youtube-{slugify(a['query'])}.json", {"query": a["query"], "summary": summary, "videos": vids})
        return _ok({"summary": summary, "top_videos": vids[:12]})

    @tool("youtube_channel_videos", "Latest uploads with stats for a channel id (a competitor, or our own channel for growth review).", {"channel_id": str, "max_results": int})
    @_safe
    async def youtube_channel_videos(a):
        vids = youtube.channel_recent_videos(settings.youtube_api_key, a["channel_id"], a.get("max_results") or 20)
        return _ok(vids)

    @tool("trends_interest", "Google Trends interest over time (0-100) for up to 5 keywords. timeframe like 'today 5-y' or 'today 12-m'; geo like 'GB', 'US' or '' for worldwide.", {"keywords": list, "timeframe": str, "geo": str})
    @_safe
    async def trends_interest(a):
        data = trends.interest_over_time(a["keywords"], a.get("timeframe") or "today 5-y", a.get("geo") or "")
        project.write_json(f"research/trends-{slugify('-'.join(a['keywords']))}.json", data)
        brief = {k: {"points": len(v), "last": v[-1]["value"] if v else None, "max": max((p["value"] for p in v), default=None)} for k, v in data.items()}
        return _ok({"summary": brief, "saved": True})

    @tool("trends_related", "Top and rising related searches for a keyword (great source of video ideas).", {"keyword": str, "geo": str})
    @_safe
    async def trends_related(a):
        return _ok(trends.related_queries(a["keyword"], geo=a.get("geo") or ""))

    @tool("forecast_demand", "Forecast search demand for a keyword over the next 26 weeks from 5 years of Google Trends data. Returns direction, growth, seasonality peaks and whether it is evergreen.", {"keyword": str, "geo": str})
    @_safe
    async def forecast_demand(a):
        data = trends.interest_over_time([a["keyword"]], "today 5-y", a.get("geo") or "")
        points = data.get(a["keyword"], [])
        result = forecast.forecast_series(points, 26)
        project.write_json(f"research/forecast-{slugify(a['keyword'])}.json", result)
        result = {k: v for k, v in result.items() if k != "forecast"} | {"forecast_sample": result.get("forecast", [])[::4]}
        return _ok(result)

    @tool(
        "score_topic",
        "Score a topic 0-100 from research numbers. production_fit is your 0-1 judgment of how well a narrated, faceless explainer suits it. category one of: " + ", ".join(scoring.RPM_BANDS),
        {"topic": str, "trend_level": float, "trend_growth": float, "median_views_per_day": float, "small_channel_share": float, "outlier_count": int, "category": str, "production_fit": float, "volatility": float},
    )
    @_safe
    async def score_topic(a):
        args = {k: a[k] for k in ("trend_level", "trend_growth", "median_views_per_day", "small_channel_share", "outlier_count", "category", "production_fit", "volatility")}
        result = scoring.score_topic(**args)
        scores = project.read_json("research/scores.json", {})
        scores[a["topic"]] = {"inputs": args, **result}
        project.write_json("research/scores.json", scores)
        return _ok(result)

    # ---------- production ----------
    @tool("parse_script", "Split script.md into scenes (one per narration paragraph, with its [visual cue]) and write a draft scenes.json. Returns word count and length.", {})
    @_safe
    async def parse_script_tool(a):
        parsed = parse_script(project.read_text("script.md"))
        existing = project.read_json("scenes.json", {}) or {}
        old = {s["narration"]: s for s in existing.get("scenes", [])}
        for s in parsed["scenes"]:  # keep visuals/audio already chosen for unchanged paragraphs
            if s["narration"] in old:
                for k in ("visual", "audio"):
                    if k in old[s["narration"]]:
                        s[k] = old[s["narration"]][k]
        plan = {"title": parsed["title"], "scenes": parsed["scenes"], "music": existing.get("music"), "captions": {"burn": True}, "pad_after_s": 0.35}
        project.write_json("scenes.json", plan)
        return _ok({k: v for k, v in parsed.items() if k != "scenes"} | {"scenes": len(parsed["scenes"])})

    @tool("stock_search", "Search licensed stock media. provider: pexels or pixabay. kind: video or photo. Results are cached; download one with stock_download using its key.", {"query": str, "provider": str, "kind": str, "count": int})
    @_safe
    async def stock_search(a):
        provider, kind, n = a.get("provider") or "pexels", a.get("kind") or "video", a.get("count") or 8
        if provider == "pexels":
            items = stock.search_pexels_videos(settings.pexels_api_key, a["query"], n) if kind == "video" else stock.search_pexels_photos(settings.pexels_api_key, a["query"], n)
        elif provider == "pixabay":
            items = stock.search_pixabay(settings.pixabay_api_key, a["query"], kind, n)
        else:
            return _err("provider must be pexels or pixabay")
        cache = project.read_json(stock_cache_rel, {})
        out = []
        for it in items:
            key = f"{it['provider']}:{it['kind']}:{it['id']}"
            cache[key] = it
            out.append({"key": key, **{k: it.get(k) for k in ("width", "height", "duration_s", "author", "alt", "page_url")}})
        project.write_json(stock_cache_rel, cache)
        return _ok(out)

    @tool("stock_download", "Download a stock result (by key from stock_search) into assets/ and record its license automatically.", {"key": str})
    @_safe
    async def stock_download(a):
        cache = project.read_json(stock_cache_rel, {})
        if a["key"] not in cache:
            return _err("unknown key; run stock_search first")
        return _ok(stock.download_asset(cache[a["key"]], root))

    @tool("music_list", "List tracks in the local licensed music library (assets/music/library.yaml).", {})
    @_safe
    async def music_list(a):
        return _ok(stock.music_library(REPO_ROOT / "assets" / "music"))

    @tool("music_use", "Copy a library track into the project, record its license, and set it as the music bed in scenes.json.", {"file": str, "volume_db": float})
    @_safe
    async def music_use(a):
        tracks = {t["file"]: t for t in stock.music_library(REPO_ROOT / "assets" / "music")}
        if a["file"] not in tracks:
            return _err(f"not in library: {a['file']}")
        res = stock.use_music_track(tracks[a["file"]], root)
        plan = project.read_json("scenes.json", {})
        plan["music"] = {"asset": res["asset"], "volume_db": a.get("volume_db") or -22}
        project.write_json("scenes.json", plan)
        return _ok(res)

    @tool("set_scene_visual", "Set a scene's visual. type: video|image (asset = path under assets/) or card (text, optional subtitle) for titles, checklists and key facts.", {"scene_id": str, "type": str, "asset": str, "text": str, "subtitle": str})
    @_safe
    async def set_scene_visual(a):
        plan = project.read_json("scenes.json")
        if not plan:
            return _err("no scenes.json; run parse_script first")
        vis: dict[str, Any] = {"type": a["type"]}
        if a["type"] in ("video", "image"):
            if not (root / (a.get("asset") or "")).is_file():
                return _err(f"asset not found: {a.get('asset')}")
            if (a["asset"]) not in ledger.entries():
                return _err("asset has no license record; download through stock_download or record it with license_record")
            vis["asset"] = a["asset"]
        elif a["type"] == "card":
            vis["text"], vis["subtitle"] = a.get("text") or "", a.get("subtitle") or ""
        else:
            return _err("type must be video, image or card")
        for s in plan["scenes"]:
            if s["id"] == a["scene_id"]:
                s["visual"] = vis
                project.write_json("scenes.json", plan)
                return _ok(f"{a['scene_id']} -> {vis}")
        return _err(f"no scene {a['scene_id']}")

    @tool("scenes_status", "Which scenes still need a visual or narration audio.", {})
    @_safe
    async def scenes_status(a):
        plan = project.read_json("scenes.json", {}) or {}
        sc = plan.get("scenes", [])
        return _ok({
            "scenes": len(sc),
            "missing_visual": [s["id"] for s in sc if not s.get("visual")],
            "missing_audio": [s["id"] for s in sc if not s.get("audio")],
            "music": plan.get("music"),
            "sample": [{"id": s["id"], "section": s["section"], "cue": s["visual_cue"], "narration": s["narration"][:90]} for s in sc if not s.get("visual")][:40],
        })

    @tool("narrate", "Generate ElevenLabs narration for every scene that has no audio yet (uses the voice in .env).", {})
    @_safe
    async def narrate(a):
        plan = project.read_json("scenes.json")
        res = tts.narrate_scenes(plan["scenes"], root, api_key=settings.elevenlabs_api_key, voice_id=settings.elevenlabs_voice_id, model_id=settings.elevenlabs_model_id)
        project.write_json("scenes.json", plan)
        return _ok(res)

    @tool("render_video", "Render scenes.json to render/final.mp4 (1080p30, -14 LUFS, captions). quick=true makes a fast low-quality preview.", {"quick": bool})
    @_safe
    async def render_video(a):
        return _ok(render(root, quick=bool(a.get("quick"))))

    @tool("make_thumbnail", "Create publish/thumbnail.png (1280x720). headline: 3-5 punchy words. background: optional asset path. badge: optional short tag like 'SCAM ALERT'.", {"headline": str, "background": str, "badge": str})
    @_safe
    async def make_thumbnail(a):
        bg = root / a["background"] if a.get("background") else None
        out = graphics.thumbnail(a["headline"], root / "publish" / "thumbnail.png", background=bg, badge=a.get("badge") or "")
        rel = str(out.relative_to(root))
        ledger.record(asset=rel, source="pipeline", license="generated_local", notes=f"background: {a.get('background') or 'none'}")
        return _ok({"thumbnail": rel, "bytes": out.stat().st_size})

    # ---------- copyright guard ----------
    @tool("check_url", "Is this URL an allowed source for assets? Other creators' platforms are always refused.", {"url": str})
    @_safe
    async def check_url(a):
        return _ok(guard.check_source_url(a["url"]))

    @tool("license_record", "Record the license of an asset you added by hand (owned recordings, CC0/CC BY files). license one of: " + ", ".join(guard.ALLOWED_LICENSES), {"asset": str, "source": str, "license": str, "url": str, "author": str, "title": str})
    @_safe
    async def license_record(a):
        if not (root / a["asset"]).is_file():
            return _err(f"asset not found: {a['asset']}")
        return _ok(ledger.record(asset=a["asset"], source=a["source"], license=a["license"], url=a.get("url") or "", author=a.get("author") or "", title=a.get("title") or ""))

    @tool("copyright_audit", "Pre-publish audit of the rendered video: every used asset must have an allowed license. Also returns the credits text for the description.", {})
    @_safe
    async def copyright_audit(a):
        manifest = project.read_json("render/manifest.json")
        if not manifest:
            return _err("no render/manifest.json; render the video first")
        used = manifest["used_assets"] + ([p for p in ("publish/thumbnail.png",) if (root / p).exists()])
        report = guard.audit_project(root, used)
        project.write_json("publish/copyright-audit.json", report)
        return _ok(report)

    # ---------- SEO / publish ----------
    @tool(
        "save_publish_package",
        "Validate and save title, description and tags to publish/. Chapters (from scene timings) and license credits are appended to the description automatically.",
        {"title": str, "description": str, "tags": list, "alt_titles": list},
    )
    @_safe
    async def save_publish_package(a):
        title, desc, tags = a["title"].strip(), a["description"].strip(), [t.strip() for t in a.get("tags") or [] if t.strip()]
        problems = []
        if len(title) > 100:
            problems.append(f"title is {len(title)} chars (max 100)")
        if len(", ".join(tags)) > 500:
            problems.append("tags exceed 500 characters")
        if "<" in desc or ">" in desc:
            problems.append("description cannot contain < or >")
        if problems:
            return _err("; ".join(problems))
        chapters = ""
        plan = project.read_json("scenes.json", {}) or {}
        if (root / "render/manifest.json").exists():
            # timings are computed during render: recompute from audio
            from .tools.media import duration

            t, seen, lines = 0.0, set(), []
            for s in plan.get("scenes", []):
                sec = s.get("section") or ""
                if sec and sec not in seen:
                    seen.add(sec)
                    lines.append(f"{int(t // 60)}:{int(t % 60):02d} {sec}")
                speech = duration(root / s["audio"]) if s.get("audio") else len(s["narration"].split()) / 145 * 60
                t += speech + float(plan.get("pad_after_s", 0.35))
            if len(lines) >= 3:
                lines[0] = "0:00 " + lines[0].split(" ", 1)[1]
                chapters = "Chapters:\n" + "\n".join(lines)
        credits = ledger.credits(project.read_json("render/manifest.json", {}).get("used_assets"))
        full = "\n\n".join(x for x in (desc, chapters, credits) if x)
        if len(full) > 5000:
            return _err(f"description is {len(full)} chars with chapters and credits (max 5000)")
        project.write_text("publish/description.txt", full)
        project.write_json("publish/metadata.json", {"title": title, "alt_titles": a.get("alt_titles") or [], "tags": tags, "description_file": "publish/description.txt"})
        return _ok({"title_chars": len(title), "description_chars": len(full), "tags": len(tags), "chapters": bool(chapters), "credits": bool(credits)})

    tools = [
        save_file, read_file, list_files, channel_profile,
        youtube_search, youtube_channel_videos, trends_interest, trends_related, forecast_demand, score_topic,
        parse_script_tool, stock_search, stock_download, music_list, music_use, set_scene_visual, scenes_status,
        narrate, render_video, make_thumbnail,
        check_url, license_record, copyright_audit,
        save_publish_package,
    ]
    return tools


def build_server(settings: Settings, project: Project):
    tools = build_tools(settings, project)
    return create_sdk_mcp_server(name=SERVER, version="0.1.0", tools=tools), [t.name for t in tools]


def mcp_name(tool_name: str) -> str:
    return f"mcp__{SERVER}__{tool_name}"
