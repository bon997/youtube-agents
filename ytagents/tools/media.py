"""Small FFmpeg/ffprobe helpers shared by the production tools."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


def require_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise MediaError(f"{tool} is not installed. Install FFmpeg: https://ffmpeg.org/download.html")


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise MediaError(f"command failed: {' '.join(cmd[:6])} ...\n{proc.stderr[-1500:]}")
    return proc


def duration(path: Path) -> float:
    proc = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    return float(json.loads(proc.stdout)["format"]["duration"])


def probe_streams(path: Path) -> list[dict]:
    proc = run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)])
    return json.loads(proc.stdout).get("streams", [])
