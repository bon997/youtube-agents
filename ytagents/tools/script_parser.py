"""Turn a script (Markdown narration + [visual cues]) into scenes.

Format:
  # Title
  ## Section heading
  [Visual cue: what should be on screen]       <- never read aloud
  Narration paragraph.                          <- one scene per paragraph
  _Italic lines_ are notes and are skipped.
"""

from __future__ import annotations

import re
from typing import Any

WORDS_PER_MINUTE = 145


def parse_script(markdown: str) -> dict[str, Any]:
    title = ""
    section = ""
    cue = ""
    scenes: list[dict[str, Any]] = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            cue = ""
            continue
        if line.startswith("[") and line.endswith("]"):
            cue = line[1:-1].strip()
            continue
        if (line.startswith("_") and line.endswith("_")) or line.startswith(">"):
            continue
        # Inline cues inside a paragraph are removed from narration
        narration = re.sub(r"\[[^\]]*\]", "", line).strip()
        if not narration:
            continue
        scenes.append(
            {
                "id": f"s{len(scenes) + 1:03d}",
                "section": section,
                "visual_cue": cue,
                "narration": narration,
            }
        )
    words = sum(len(s["narration"].split()) for s in scenes)
    return {
        "title": title,
        "scenes": scenes,
        "word_count": words,
        "estimated_minutes": round(words / WORDS_PER_MINUTE, 1),
        "sections": list(dict.fromkeys(s["section"] for s in scenes if s["section"])),
    }
