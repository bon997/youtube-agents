"""SRT captions from scene narration and the real audio durations."""

from __future__ import annotations

import re
from typing import Any

MAX_CHARS_PER_LINE = 42
MAX_LINES = 2


def _ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _chunks(text: str) -> list[str]:
    """Pack narration into caption cards of at most 2 lines x 42 chars. A new sentence starts a new card."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    cards: list[str] = []
    for sentence in sentences:
        lines: list[str] = []
        cur = ""
        for w in sentence.split():
            trial = f"{cur} {w}".strip()
            if len(trial) <= MAX_CHARS_PER_LINE or not cur:
                cur = trial
                continue
            lines.append(cur)
            cur = w
            if len(lines) == MAX_LINES:
                cards.append("\n".join(lines))
                lines = []
        if cur:
            lines.append(cur)
        if lines:
            cards.append("\n".join(lines))
    return [_balance(c) for c in cards if c]


def _balance(card: str) -> str:
    """Re-split a two-line card so both lines are similar length (easier to read)."""
    words = card.split()
    flat = " ".join(words)
    if len(flat) <= MAX_CHARS_PER_LINE:
        return flat
    best, best_diff = card, 10**9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if len(a) <= MAX_CHARS_PER_LINE and len(b) <= MAX_CHARS_PER_LINE and abs(len(a) - len(b)) < best_diff:
            best, best_diff = f"{a}\n{b}", abs(len(a) - len(b))
    return best


def build_srt(scenes: list[dict[str, Any]]) -> str:
    """scenes need 'narration', 'start' and 'speech_duration' (seconds)."""
    out = []
    n = 1
    for scene in scenes:
        cards = _chunks(scene["narration"])
        total_chars = sum(len(c) for c in cards) or 1
        t = scene["start"]
        for card in cards:
            dur = scene["speech_duration"] * len(card) / total_chars
            out.append(f"{n}\n{_ts(t)} --> {_ts(t + dur)}\n{card}\n")
            n += 1
            t += dur
    return "\n".join(out)
