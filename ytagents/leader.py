"""The Team Leader: one Claude agent that directs the specialists as subagents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, ToolUseBlock, query

from .agent_tools import build_server, mcp_name
from .agents import FILES, all_tool_names, build_agents, prompt
from .config import Settings
from .workspace import Project

MODES = {
    "research": "Run the research phase only (niche-scout, demand-forecaster, market-analyst) and write research/decision.md with your recommended topic and angle. Do not start production.",
    "produce": "script.md is already approved. Skip research and the scriptwriter. Run media-producer, copyright-guard and seo-thumbnail, with your quality gates.",
    "full": "Run the whole pipeline: research, decision, script, production, copyright audit, publish package.",
    "growth": "Run the growth-analyst on the channel and write research/growth-report.md, then recommend the next three videos.",
}


def build_options(settings: Settings, project: Project, *, max_turns: int = 200, budget_usd: float | None = None) -> ClaudeAgentOptions:
    server, _ = build_server(settings, project)
    leader_tools = [mcp_name(n) for n in FILES] + ["Agent", "Task"]  # "Task" is the older name of the subagent tool
    allowed = sorted(set(leader_tools) | set(all_tool_names()))
    return ClaudeAgentOptions(
        system_prompt=prompt("leader"),
        model=settings.model,
        agents=build_agents(settings.model),
        mcp_servers={"yt": server},
        allowed_tools=allowed,
        # Everything not listed above is refused without asking: no shell, no writes outside the project.
        permission_mode="dontAsk",
        cwd=str(project.root),
        setting_sources=[],  # do not load any local Claude Code settings, hooks or CLAUDE.md
        max_turns=max_turns,
        max_budget_usd=budget_usd,
        env={"ANTHROPIC_API_KEY": settings.anthropic_api_key} if settings.anthropic_api_key else {},
    )


def _brief(mode: str, request: str, settings: Settings, project: Project) -> str:
    missing = settings.missing()
    return (
        f"Project folder: {project.slug}\n"
        f"Channel: {settings.channel().get('name', settings.channel_slug)}\n"
        f"Mode: {mode}. {MODES[mode]}\n\n"
        f"Request from the channel owner:\n{request}\n\n"
        f"Integrations not configured (work around them and report): {json.dumps(missing) if missing else 'none'}\n"
    )


async def run_leader(
    settings: Settings,
    project: Project,
    request: str,
    *,
    mode: str = "full",
    max_turns: int = 200,
    budget_usd: float | None = None,
    on_event: Callable[[str], None] = print,
) -> dict[str, Any]:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {sorted(MODES)}")
    options = build_options(settings, project, max_turns=max_turns, budget_usd=budget_usd)
    result: dict[str, Any] = {}
    async for msg in query(prompt=_brief(mode, request, settings, project), options=options):
        if isinstance(msg, AssistantMessage):
            who = "leader" if msg.parent_tool_use_id is None else "specialist"
            for block in msg.content:
                if isinstance(block, TextBlock) and block.text.strip() and who == "leader":
                    on_event(f"[leader] {block.text.strip()}")
                elif isinstance(block, ToolUseBlock):
                    if block.name in ("Agent", "Task"):
                        on_event(f"[leader -> {block.input.get('subagent_type', '?')}] {str(block.input.get('description', ''))[:100]}")
                    else:
                        on_event(f"  [{who}] {block.name.replace('mcp__yt__', '')}")
        elif isinstance(msg, ResultMessage):
            result = {
                "ok": not msg.is_error,
                "turns": msg.num_turns,
                "cost_usd": getattr(msg, "total_cost_usd", None),
                "summary": msg.result,
            }
    (Path(project.root) / "run-log.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return result
