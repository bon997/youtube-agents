import json
import math
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from ytagents.tools.captions import build_srt
from ytagents.tools.copyright import LicenseLedger, audit_project, check_source_url
from ytagents.tools.forecast import forecast_series
from ytagents.tools.scoring import score_topic
from ytagents.tools.script_parser import parse_script
from ytagents.workspace import Project

SAMPLE = Path(__file__).resolve().parent.parent / "channels" / "before-you-click" / "scripts" / "sample.md"


def test_parse_script_skips_cues_and_notes():
    p = parse_script(SAMPLE.read_text())
    assert p["title"].startswith("Sample")
    assert p["sections"] == ["Hook", "The check", "Outro"]
    assert all("[" not in s["narration"] for s in p["scenes"])
    assert p["scenes"][0]["visual_cue"].startswith("Close up")
    assert p["word_count"] > 50


def test_captions_line_limits():
    scenes = [{"narration": "word " * 60, "start": 0.0, "speech_duration": 20.0}]
    srt = build_srt(scenes)
    for block in srt.strip().split("\n\n"):
        lines = block.splitlines()[2:]
        assert 1 <= len(lines) <= 2
        assert all(len(l) <= 42 for l in lines)
    assert "00:00:20,000" in srt or "00:00:19" in srt


def _series(n, fn):
    start = date(2021, 1, 3)
    return [{"date": (start + timedelta(weeks=i)).isoformat(), "value": fn(i)} for i in range(n)]


def test_forecast_rising_and_seasonal():
    rising = forecast_series(_series(60, lambda i: 10 + i), 12)
    assert rising["direction"] == "rising"
    seasonal = forecast_series(_series(260, lambda i: 50 + 30 * math.sin(2 * math.pi * i / 52)), 26)
    assert "seasonality" in seasonal["method"]
    assert len(seasonal["forecast"]) == 26
    assert forecast_series(_series(3, lambda i: 1))["error"]


def test_scoring_verdicts():
    good = score_topic(trend_level=70, trend_growth=0.2, median_views_per_day=3000, small_channel_share=0.5, outlier_count=5, category="finance_security", production_fit=0.9, volatility=0.2)
    bad = score_topic(trend_level=5, trend_growth=-0.4, median_views_per_day=10, small_channel_share=0.0, outlier_count=0, category="gaming", production_fit=0.2, volatility=0.9)
    assert good["verdict"] == "go" and bad["verdict"] == "skip"
    assert good["score"] > bad["score"]


def test_copyright_blocks_other_creators(tmp_path):
    assert not check_source_url("https://www.youtube.com/watch?v=abc")["allowed"]
    assert not check_source_url("https://www.tiktok.com/@x/video/1")["allowed"]
    assert not check_source_url("https://example.com/a.mp4")["allowed"]
    assert check_source_url("https://videos.pexels.com/video-files/1/a.mp4")["allowed"]
    ledger = LicenseLedger(tmp_path / "licenses.jsonl")
    with pytest.raises(ValueError):
        ledger.record(asset="assets/a.mp4", source="youtube", license="pexels", url="https://youtu.be/abc")
    with pytest.raises(ValueError):
        ledger.record(asset="assets/a.mp4", source="x", license="all_rights_reserved")


def test_audit_finds_unlicensed(tmp_path):
    ledger = LicenseLedger(tmp_path / "licenses.jsonl")
    ledger.record(asset="assets/ok.mp4", source="pexels", license="pexels", url="https://www.pexels.com/video/1", author="Ann")
    ledger.record(asset="assets/song.mp3", source="local_library", license="cc_by", title="Song", author="Bob")
    report = audit_project(tmp_path, ["assets/ok.mp4", "assets/song.mp3", "assets/mystery.mp4"])
    assert not report["passed"]
    assert report["problems"] == [{"asset": "assets/mystery.mp4", "problem": "no license record"}]
    assert report["needs_credit"] == ["assets/song.mp3"]
    assert "Song by Bob" in report["credits_text"]


def test_project_paths_cannot_escape(tmp_path):
    p = Project.open(tmp_path, "My Video!")
    assert p.slug == "my-video"
    p.write_text("research/a.md", "x")
    assert "research/a.md" in p.listing()
    with pytest.raises(ValueError):
        p.write_text("../../etc/passwd", "x")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_render_end_to_end(tmp_path):
    from ytagents.tools.render import render

    p = Project.open(tmp_path, "render")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25", "-t", "2", str(p.root / "assets/clip.mp4")], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=300:d=2", "-af", "volume=-25dB", str(p.root / "audio/s001.mp3")], check=True, capture_output=True)
    ledger = LicenseLedger(p.root / "licenses.jsonl")
    ledger.record(asset="assets/clip.mp4", source="pexels", license="pexels", url="https://www.pexels.com/video/1")
    ledger.record(asset="audio/s001.mp3", source="elevenlabs", license="generated_tts")
    p.write_json("scenes.json", {"title": "T", "scenes": [
        {"id": "s001", "section": "Hook", "narration": "Hello there, this is a test.", "audio": "audio/s001.mp3", "visual": {"type": "video", "asset": "assets/clip.mp4"}},
        {"id": "s002", "section": "End", "narration": "Before you click, check.", "visual": {"type": "card", "text": "BEFORE YOU CLICK"}},
    ]})
    m = render(p.root, quick=True)
    assert m["resolution"] == "1920x1080@30"
    assert abs(m["loudness_lufs"] - (-14.0)) <= 1.0
    assert (p.root / "render/final.mp4").stat().st_size > 10_000
    assert "render/cards/s002.png" in m["used_assets"]
    assert audit_project(p.root, m["used_assets"])["passed"]
