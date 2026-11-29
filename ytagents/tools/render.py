"""FFmpeg renderer: scenes.json -> render/final.mp4 (1080p30, H.264, AAC, -14 LUFS, captions).

scenes.json:
{
  "title": "...",
  "scenes": [
    {"id": "s001", "narration": "...", "audio": "audio/s001.mp3",
     "visual": {"type": "video", "asset": "assets/pexels-video-123.mp4"}},
    {"id": "s002", "narration": "...", "audio": "audio/s002.mp3",
     "visual": {"type": "image", "asset": "assets/pexels-photo-9.jpg"}},
    {"id": "s003", "narration": "...",
     "visual": {"type": "card", "text": "BEFORE YOU CLICK", "subtitle": "Scam awareness"}}
  ],
  "music": {"asset": "assets/music-calm.mp3", "volume_db": -22},
  "captions": {"burn": true},
  "pad_after_s": 0.35
}
A scene without audio is timed from its word count (useful for a silent preview before TTS).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .captions import build_srt
from .copyright import LicenseLedger
from .graphics import text_card
from .media import MediaError, duration, require_ffmpeg, run

W, H, FPS = 1920, 1080, 30
TARGET_LUFS = -14.0
TRUE_PEAK = -1.0
WPM = 145


def _scene_clip(scene: dict[str, Any], dur: float, root: Path, out: Path, quick: bool) -> None:
    vis = scene.get("visual") or {"type": "card", "text": scene.get("section") or ""}
    kind = vis.get("type", "card")
    preset = ["-preset", "veryfast", "-crf", "23"] if quick else ["-preset", "medium", "-crf", "16"]
    common_out = ["-t", f"{dur:.3f}", "-r", str(FPS), "-an", "-c:v", "libx264", *preset, "-pix_fmt", "yuv420p", str(out)]
    fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"

    if kind == "card":
        img = root / "render" / "cards" / f"{scene['id']}.png"
        text_card(vis.get("text") or " ", img, subtitle=vis.get("subtitle", ""))
        vis_path, kind = img, "still"
    else:
        vis_path = root / vis["asset"]
        if not vis_path.exists():
            raise MediaError(f"scene {scene['id']}: missing asset {vis['asset']}")

    if kind == "video":
        run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(vis_path), "-vf", f"{fit},fps={FPS}", *common_out])
    elif kind == "still":
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(vis_path), "-vf", fit, *common_out])
    elif kind == "image":
        frames = max(1, int(dur * FPS))
        # Slow Ken Burns push-in. Upscale first so the zoom does not jitter.
        zoom = (
            f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
            f"zoompan=z='min(zoom+0.0007,1.15)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},setsar=1"
        )
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(vis_path), "-vf", zoom, *common_out])
    else:
        raise MediaError(f"scene {scene['id']}: unknown visual type {kind}")


def _scene_audio(scene: dict[str, Any], dur: float, root: Path, out: Path) -> None:
    if scene.get("audio"):
        src = root / scene["audio"]
        run(["ffmpeg", "-y", "-i", str(src), "-af", f"aresample=48000,apad=whole_dur={dur:.3f}", "-t", f"{dur:.3f}", "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    else:
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.3f}", "-c:a", "pcm_s16le", str(out)])


def _concat(files: list[Path], out: Path, extra: list[str]) -> None:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{f.resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), *extra, str(out)])


def _loudnorm_measure(path: Path, pre_filter: str = "") -> dict[str, str]:
    chain = (pre_filter + "," if pre_filter else "") + f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK}:LRA=11:print_format=json"
    proc = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", chain, "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not m:
        raise MediaError("could not read loudnorm measurement")
    return json.loads(m.group(0))


def measure_loudness(path: Path) -> float:
    """Integrated loudness (LUFS) of a file's audio."""
    return float(_loudnorm_measure(path)["input_i"])


def render(project_root: Path, *, quick: bool = False, burn_captions: bool | None = None) -> dict[str, Any]:
    require_ffmpeg()
    root = Path(project_root)
    plan = json.loads((root / "scenes.json").read_text(encoding="utf-8"))
    scenes = plan["scenes"]
    if not scenes:
        raise MediaError("scenes.json has no scenes")
    pad = float(plan.get("pad_after_s", 0.35))
    work = root / "render" / "work"
    work.mkdir(parents=True, exist_ok=True)

    # 1. Timing from real narration length
    t = 0.0
    for s in scenes:
        speech = duration(root / s["audio"]) if s.get("audio") else max(1.5, len(s["narration"].split()) / WPM * 60)
        s["speech_duration"] = speech
        s["start"] = t
        s["duration"] = speech + pad
        t += s["duration"]
    total = t

    # 2. Per-scene video and audio
    vclips, aclips = [], []
    for s in scenes:
        v, a = work / f"{s['id']}.mp4", work / f"{s['id']}.wav"
        _scene_clip(s, s["duration"], root, v, quick)
        _scene_audio(s, s["duration"], root, a)
        vclips.append(v)
        aclips.append(a)
    video = work / "video.mp4"
    _concat(vclips, video, ["-c", "copy"])
    voice = work / "voice.wav"
    _concat(aclips, voice, ["-c:a", "pcm_s16le"])

    # 3. Music bed, ducked under the voice
    music = plan.get("music") or {}
    mix = work / "mix.wav"
    if music.get("asset"):
        vol = float(music.get("volume_db", -22))
        fade_start = max(0.0, total - 3)
        fc = (
            f"[1:a]aresample=48000,volume={vol}dB,afade=t=in:d=2,afade=t=out:st={fade_start:.2f}:d=3[m];"
            f"[m][0:a]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];"
            f"[0:a][duck]amix=inputs=2:duration=first:normalize=0[out]"
        )
        run(["ffmpeg", "-y", "-i", str(voice), "-stream_loop", "-1", "-i", str(root / music["asset"]), "-filter_complex", fc, "-map", "[out]", "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(mix)])
    else:
        mix = voice

    # 4. Two-pass loudness normalisation to -14 LUFS (YouTube's playback reference)
    has_speech = any(s.get("audio") for s in scenes) or bool(music.get("asset"))
    final_audio = work / "final.wav"
    if has_speech:
        m = _loudnorm_measure(mix)
        ln = (
            f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
        )
        run(["ffmpeg", "-y", "-i", str(mix), "-af", f"{ln},aresample=48000", "-c:a", "pcm_s16le", str(final_audio)])
    else:
        final_audio = mix

    # 5. Captions
    srt = root / "render" / "captions.srt"
    srt.write_text(build_srt(scenes), encoding="utf-8")
    burn = plan.get("captions", {}).get("burn", True) if burn_captions is None else burn_captions

    # 6. Final mux. Run from the render folder so the subtitles filter gets a plain relative path (Windows-safe).
    final = root / "render" / "final.mp4"
    vf = []
    if burn:
        style = "FontName=Arial,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,MarginV=40,Alignment=2"
        vf = ["-vf", f"subtitles=captions.srt:force_style='{style}'"]
    v_codec = ["-c:v", "libx264", "-preset", "veryfast" if quick else "slow", "-crf", "23" if quick else "18", "-pix_fmt", "yuv420p"] if burn else ["-c:v", "copy"]
    import subprocess

    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(video.resolve()), "-i", str(final_audio.resolve()), *vf, "-map", "0:v", "-map", "1:a",
         *v_codec, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", "final.mp4"],
        cwd=root / "render", capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise MediaError(f"final mux failed:\n{proc.stderr[-1500:]}")

    used = sorted({s["visual"]["asset"] for s in scenes if (s.get("visual") or {}).get("asset")} | {s["audio"] for s in scenes if s.get("audio")} | ({music["asset"]} if music.get("asset") else set()))
    # Cards are generated by this pipeline: record them so the audit sees every input
    ledger = LicenseLedger(root / "licenses.jsonl")
    known = ledger.entries()
    for s in scenes:
        if (s.get("visual") or {"type": "card"}).get("type", "card") == "card":
            rel = f"render/cards/{s['id']}.png"
            if rel not in known:
                ledger.record(asset=rel, source="pipeline", license="generated_local")
            used.append(rel)

    manifest = {
        "output": "render/final.mp4",
        "captions": "render/captions.srt",
        "duration_s": round(total, 2),
        "scenes": len(scenes),
        "loudness_lufs": round(measure_loudness(final), 1) if has_speech else None,
        "resolution": f"{W}x{H}@{FPS}",
        "captions_burned": bool(burn),
        "used_assets": sorted(set(used)),
        "quick": quick,
    }
    (root / "render" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
