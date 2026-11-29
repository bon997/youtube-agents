"""ElevenLabs text to speech. One audio file per scene so timing and captions line up.

Start with a stock voice (ELEVENLABS_VOICE_ID from the ElevenLabs voice library).
When your Professional Voice Clone is ready, put its voice id in .env: nothing else changes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

from .copyright import LicenseLedger

API = "https://api.elevenlabs.io/v1"


class TTSError(RuntimeError):
    pass


def synthesize(
    text: str,
    dest: Path,
    *,
    api_key: str,
    voice_id: str,
    model_id: str = "eleven_multilingual_v2",
    previous_text: str = "",
    next_text: str = "",
    stability: float = 0.5,
    similarity_boost: float = 0.75,
    style: float = 0.0,
) -> Path:
    if not api_key or not voice_id:
        raise TTSError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set")
    body: dict[str, Any] = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
            "style": style,
            "use_speaker_boost": True,
        },
    }
    # Context from neighbouring scenes keeps intonation natural across clips
    if previous_text:
        body["previous_text"] = previous_text
    if next_text:
        body["next_text"] = next_text
    r = requests.post(
        f"{API}/text-to-speech/{voice_id}",
        params={"output_format": "mp3_44100_192"},
        headers={"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        json=body,
        timeout=180,
    )
    if r.status_code != 200:
        raise TTSError(f"ElevenLabs failed ({r.status_code}): {r.text[:300]}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return dest


def narrate_scenes(scenes: list[dict[str, Any]], project_root: Path, *, api_key: str, voice_id: str, model_id: str, only_missing: bool = True) -> list[dict[str, Any]]:
    """Generate audio/<scene id>.mp3 for each scene and record it in the license ledger."""
    ledger = LicenseLedger(Path(project_root) / "licenses.jsonl")
    done = []
    for i, scene in enumerate(scenes):
        rel = f"audio/{scene['id']}.mp3"
        dest = Path(project_root) / rel
        if only_missing and dest.exists() and dest.stat().st_size > 0:
            scene["audio"] = rel
            continue
        synthesize(
            scene["narration"],
            dest,
            api_key=api_key,
            voice_id=voice_id,
            model_id=model_id,
            previous_text=scenes[i - 1]["narration"] if i > 0 else "",
            next_text=scenes[i + 1]["narration"] if i + 1 < len(scenes) else "",
        )
        ledger.record(asset=rel, source="elevenlabs", license="generated_tts", notes=f"voice {voice_id}, model {model_id}")
        scene["audio"] = rel
        done.append(rel)
    return [{"generated": len(done), "total": len(scenes)}]
