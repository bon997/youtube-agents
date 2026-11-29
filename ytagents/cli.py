"""Command line entry point: `ytagents <command>`.

Agent commands (need ANTHROPIC_API_KEY):
  ytagents research "seed topic"            Leader runs the research team, recommends a topic
  ytagents make "topic" [--script file.md]  Full pipeline (or production only when a script is given)
  ytagents growth --channel-id UC...        Growth review of a published channel
  ytagents run "anything" --mode full       Free-form request to the Leader

Direct commands (no Claude needed):
  ytagents doctor                           Check keys and FFmpeg
  ytagents scenes <project>                 Parse script.md into scenes.json
  ytagents preview <project>                Silent quick render with cards only (pipeline smoke test)
  ytagents render <project> [--quick]       Render scenes.json
  ytagents audit <project>                  Copyright audit of the last render
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path

from .config import load_settings
from .workspace import Project


def _project(settings, name: str) -> Project:
    return Project.open(settings.workspace, name)


def cmd_doctor(settings, _args) -> int:
    print(f"Channel profile : {settings.channel_dir / 'channel.yaml'} ({'found' if (settings.channel_dir / 'channel.yaml').exists() else 'MISSING'})")
    print(f"Workspace       : {settings.workspace}")
    print(f"Model           : {settings.model}")
    for tool in ("ffmpeg", "ffprobe"):
        print(f"{tool:<16}: {shutil.which(tool) or 'NOT FOUND (install FFmpeg)'}")
    missing = settings.missing()
    if not missing:
        print("All keys set.")
    for key, why in missing.items():
        print(f"missing {key:<22} -> needed for {why}")
    return 0


def cmd_scenes(settings, args) -> int:
    from .tools.script_parser import parse_script

    p = _project(settings, args.project)
    if args.script:
        p.write_text("script.md", Path(args.script).read_text(encoding="utf-8"))
    parsed = parse_script(p.read_text("script.md"))
    p.write_json("scenes.json", {"title": parsed["title"], "scenes": parsed["scenes"], "music": None, "captions": {"burn": True}, "pad_after_s": 0.35})
    print(json.dumps({k: v for k, v in parsed.items() if k != "scenes"} | {"scenes": len(parsed["scenes"])}, indent=2))
    return 0


def cmd_preview(settings, args) -> int:
    """Cards-only silent render: proves FFmpeg, fonts and captions work before any keys are set."""
    from .tools.render import render

    p = _project(settings, args.project)
    plan = p.read_json("scenes.json")
    if not plan:
        print("No scenes.json. Run: ytagents scenes <project> --script <file.md>")
        return 1
    for s in plan["scenes"]:
        s.setdefault("visual", {"type": "card", "text": s.get("visual_cue") or s.get("section") or plan["title"], "subtitle": s.get("section", "")})
        if s["visual"].get("type") == "card" and len(s["visual"].get("text", "")) > 80:
            s["visual"]["text"] = s["visual"]["text"][:77] + "..."
    p.write_json("scenes.json", plan)
    print(json.dumps(render(p.root, quick=True), indent=2))
    return 0


def cmd_render(settings, args) -> int:
    from .tools.render import render

    print(json.dumps(render(_project(settings, args.project).root, quick=args.quick), indent=2))
    return 0


def cmd_audit(settings, args) -> int:
    from .tools.copyright import audit_project

    p = _project(settings, args.project)
    manifest = p.read_json("render/manifest.json")
    if not manifest:
        print("No render/manifest.json yet. Render first.")
        return 1
    report = audit_project(p.root, manifest["used_assets"])
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 2


def _run_agents(settings, project: Project, request: str, mode: str, args) -> int:
    from .leader import run_leader

    if not settings.anthropic_api_key:
        print("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add it.")
        return 1
    print(f"Project: {project.root}\n")
    result = asyncio.run(run_leader(settings, project, request, mode=mode, max_turns=args.max_turns, budget_usd=args.budget))
    print("\n" + json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


def cmd_research(settings, args) -> int:
    project = _project(settings, args.name or f"research-{args.seed}")
    return _run_agents(settings, project, f"Find the best next video for the channel around: {args.seed}", "research", args)


def cmd_make(settings, args) -> int:
    project = _project(settings, args.name or args.topic)
    mode = "full"
    if args.script:
        project.write_text("script.md", Path(args.script).read_text(encoding="utf-8"))
        mode = "produce"
    return _run_agents(settings, project, f"Make a video about: {args.topic}", mode, args)


def cmd_growth(settings, args) -> int:
    project = _project(settings, args.name or "growth-review")
    return _run_agents(settings, project, f"Review the channel {args.channel_id} and recommend the next videos.", "growth", args)


def cmd_run(settings, args) -> int:
    project = _project(settings, args.name or args.request[:40])
    return _run_agents(settings, project, args.request, args.mode, args)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ytagents", description="YouTube agent team")
    ap.add_argument("--env", help="path to a .env file")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def agent_flags(p):
        p.add_argument("--name", help="project folder name (default from the topic)")
        p.add_argument("--max-turns", type=int, default=200)
        p.add_argument("--budget", type=float, default=None, help="stop if the run would cost more than this many USD")

    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)

    p = sub.add_parser("research"); p.add_argument("seed"); agent_flags(p); p.set_defaults(fn=cmd_research)
    p = sub.add_parser("make"); p.add_argument("topic"); p.add_argument("--script"); agent_flags(p); p.set_defaults(fn=cmd_make)
    p = sub.add_parser("growth"); p.add_argument("--channel-id", required=True); agent_flags(p); p.set_defaults(fn=cmd_growth)
    p = sub.add_parser("run"); p.add_argument("request"); p.add_argument("--mode", default="full", choices=["research", "produce", "full", "growth"]); agent_flags(p); p.set_defaults(fn=cmd_run)

    p = sub.add_parser("scenes"); p.add_argument("project"); p.add_argument("--script"); p.set_defaults(fn=cmd_scenes)
    p = sub.add_parser("preview"); p.add_argument("project"); p.set_defaults(fn=cmd_preview)
    p = sub.add_parser("render"); p.add_argument("project"); p.add_argument("--quick", action="store_true"); p.set_defaults(fn=cmd_render)
    p = sub.add_parser("audit"); p.add_argument("project"); p.set_defaults(fn=cmd_audit)

    args = ap.parse_args(argv)
    settings = load_settings(args.env)
    return args.fn(settings, args)


if __name__ == "__main__":
    sys.exit(main())
