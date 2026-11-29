"""The specialist agents: who they are, which tools each may use, and which model runs them."""

from __future__ import annotations

from importlib import resources

from claude_agent_sdk import AgentDefinition

from .agent_tools import mcp_name

FILES = ["save_file", "read_file", "list_files", "channel_profile"]
RESEARCH = ["youtube_search", "youtube_channel_videos", "trends_interest", "trends_related", "forecast_demand", "score_topic"]
WEB = ["WebSearch", "WebFetch"]  # built-in Claude Code tools, for fact-checking


def prompt(name: str) -> str:
    return resources.files("ytagents.prompts").joinpath(f"{name}.md").read_text(encoding="utf-8")


def _tools(*names: str, web: bool = False) -> list[str]:
    return [mcp_name(n) for n in names] + (WEB if web else [])


SPECS: dict[str, dict] = {
    "niche-scout": {
        "description": "Finds and ranks video topics/niches using YouTube search data and Google Trends. Use first in any new research.",
        "tools": _tools(*FILES, *RESEARCH),
    },
    "demand-forecaster": {
        "description": "Forecasts 6-month search demand, seasonality and best publishing window for shortlisted topics.",
        "tools": _tools(*FILES, "trends_interest", "trends_related", "forecast_demand"),
    },
    "market-analyst": {
        "description": "Analyses competing videos and channels, content gaps, winning angles and monetization for a topic.",
        "tools": _tools(*FILES, "youtube_search", "youtube_channel_videos", "score_topic"),
    },
    "scriptwriter": {
        "description": "Writes the fact-checked narration script (script.md) with [visual cues] and sources.",
        "tools": _tools(*FILES, "parse_script", web=True),
    },
    "media-producer": {
        "description": "Produces the video: narration (ElevenLabs), licensed stock footage, music, captions, FFmpeg render to render/final.mp4.",
        "tools": _tools(*FILES, "parse_script", "scenes_status", "stock_search", "stock_download", "music_list", "music_use", "set_scene_visual", "narrate", "render_video", "check_url", "license_record"),
    },
    "copyright-guard": {
        "description": "Audits every asset's license before publishing and blocks anything not owned, generated or licensed.",
        "tools": _tools(*FILES, "copyright_audit", "check_url", "license_record"),
    },
    "seo-thumbnail": {
        "description": "Writes title, description and tags (publish package) and creates the thumbnail.",
        "tools": _tools(*FILES, "save_publish_package", "make_thumbnail", "youtube_search"),
    },
    "growth-analyst": {
        "description": "Reviews published videos' performance and recommends next topics and experiments.",
        "tools": _tools(*FILES, "youtube_channel_videos", "youtube_search"),
    },
}


def build_agents(model: str) -> dict[str, AgentDefinition]:
    return {
        name: AgentDefinition(description=spec["description"], prompt=prompt(name), tools=spec["tools"], model=model)
        for name, spec in SPECS.items()
    }


def all_tool_names() -> list[str]:
    names: set[str] = set()
    for spec in SPECS.values():
        names.update(spec["tools"])
    return sorted(names)
