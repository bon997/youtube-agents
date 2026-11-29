"""Settings loaded from the environment (.env) and the channel profile."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    anthropic_api_key: str = ""
    model: str = "claude-opus-5-5"
    youtube_api_key: str = ""
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = ""
    elevenlabs_model_id: str = "eleven_multilingual_v2"
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    workspace: Path = field(default_factory=lambda: REPO_ROOT / "workspace")
    channel_slug: str = "before-you-click"

    @property
    def channel_dir(self) -> Path:
        return REPO_ROOT / "channels" / self.channel_slug

    def channel(self) -> dict[str, Any]:
        path = self.channel_dir / "channel.yaml"
        if not path.exists():
            return {"name": self.channel_slug, "slug": self.channel_slug}
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    def missing(self) -> dict[str, str]:
        """Which optional integrations are not configured, with what they unlock."""
        needs = {
            "ANTHROPIC_API_KEY": (self.anthropic_api_key, "the agents themselves"),
            "YOUTUBE_API_KEY": (self.youtube_api_key, "Niche Scout, Market Analyst, Growth Analyst"),
            "ELEVENLABS_API_KEY": (self.elevenlabs_api_key, "narration (text to speech)"),
            "ELEVENLABS_VOICE_ID": (self.elevenlabs_voice_id, "which voice to narrate with"),
            "PEXELS_API_KEY": (self.pexels_api_key, "stock footage and photos"),
            "PIXABAY_API_KEY": (self.pixabay_api_key, "more stock footage and photos"),
        }
        return {k: why for k, (v, why) in needs.items() if not v}


def load_settings(env_file: str | Path | None = None) -> Settings:
    load_dotenv(env_file or REPO_ROOT / ".env", override=False)
    ws = Path(os.getenv("YTA_WORKSPACE", "workspace"))
    if not ws.is_absolute():
        ws = REPO_ROOT / ws
    return Settings(
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        model=os.getenv("YTA_MODEL", "claude-opus-5-5"),
        youtube_api_key=os.getenv("YOUTUBE_API_KEY", ""),
        elevenlabs_api_key=os.getenv("ELEVENLABS_API_KEY", ""),
        elevenlabs_voice_id=os.getenv("ELEVENLABS_VOICE_ID", ""),
        elevenlabs_model_id=os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
        pexels_api_key=os.getenv("PEXELS_API_KEY", ""),
        pixabay_api_key=os.getenv("PIXABAY_API_KEY", ""),
        workspace=ws,
        channel_slug=os.getenv("YTA_CHANNEL", "before-you-click"),
    )
