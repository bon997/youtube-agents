"""Per-video project folders. Every agent reads and writes inside one project.

workspace/<slug>/
  brief.json          Team Leader's brief and status
  research/           Niche Scout, Demand Forecaster, Market Analyst notes
  script.md           Scriptwriter output (narration + [visual cues])
  scenes.json         Media Producer's scene plan
  audio/              narration clips
  assets/             downloaded footage, images, music
  licenses.jsonl      Copyright Guard ledger (one line per asset)
  render/             final.mp4, captions.srt
  publish/            title, description, tags, thumbnail.png
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SUBDIRS = ("research", "audio", "assets", "render", "publish")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "video"


@dataclass
class Project:
    root: Path

    @classmethod
    def open(cls, workspace: Path, name: str) -> "Project":
        root = Path(workspace) / slugify(name)
        for sub in SUBDIRS:
            (root / sub).mkdir(parents=True, exist_ok=True)
        return cls(root)

    @property
    def slug(self) -> str:
        return self.root.name

    def path(self, relative: str) -> Path:
        """Resolve a path inside the project, refusing anything that escapes it."""
        p = (self.root / relative).resolve()
        if p != self.root.resolve() and self.root.resolve() not in p.parents:
            raise ValueError(f"path escapes the project folder: {relative}")
        return p

    def write_text(self, relative: str, text: str) -> Path:
        p = self.path(relative)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def read_text(self, relative: str) -> str:
        return self.path(relative).read_text(encoding="utf-8")

    def write_json(self, relative: str, data: Any) -> Path:
        return self.write_text(relative, json.dumps(data, indent=2, ensure_ascii=False))

    def read_json(self, relative: str, default: Any = None) -> Any:
        p = self.path(relative)
        if not p.exists():
            return default
        return json.loads(p.read_text(encoding="utf-8"))

    def listing(self) -> list[str]:
        return sorted(
            str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file()
        )
