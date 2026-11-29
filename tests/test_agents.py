import asyncio

from ytagents.agent_tools import build_server, build_tools, mcp_name
from ytagents.agents import SPECS, build_agents
from ytagents.config import Settings
from ytagents.leader import MODES, build_options
from ytagents.workspace import Project


def _setup(tmp_path):
    s = Settings(workspace=tmp_path)
    return s, Project.open(tmp_path, "t")


def test_every_agent_tool_exists(tmp_path):
    s, p = _setup(tmp_path)
    _, names = build_server(s, p)
    available = {mcp_name(n) for n in names} | {"WebSearch", "WebFetch"}
    for name, spec in SPECS.items():
        missing = set(spec["tools"]) - available
        assert not missing, f"{name} references unknown tools {missing}"
    agents = build_agents("claude-opus-5-5")
    assert set(agents) == set(SPECS)
    assert all(a.prompt.strip() for a in agents.values())


def test_leader_options_are_locked_down(tmp_path):
    s, p = _setup(tmp_path)
    o = build_options(s, p)
    assert o.permission_mode == "dontAsk"
    assert "Bash" not in o.allowed_tools
    assert "Agent" in o.allowed_tools
    assert o.cwd == str(p.root)
    assert set(MODES) == {"research", "produce", "full", "growth"}


def test_tools_run_without_claude(tmp_path):
    s, p = _setup(tmp_path)
    tools = {t.name: t for t in build_tools(s, p)}

    def call(name, **args):
        return asyncio.run(tools[name].handler(args))

    call("save_file", path="script.md", content="# T\n## Hook\n[Phone]\nHello there.\n\nSecond line.")
    r = call("parse_script")
    assert '"scenes": 2' in r["content"][0]["text"]
    r = call("set_scene_visual", scene_id="s001", type="card", text="HELLO", asset="", subtitle="")
    assert not r.get("is_error")
    # Unlicensed asset is refused
    p.write_text("assets/x.mp4", "fake")
    r = call("set_scene_visual", scene_id="s002", type="video", asset="assets/x.mp4", text="", subtitle="")
    assert r.get("is_error")
    # Missing key gives a clean error, not a crash
    r = call("youtube_search", query="scams", published_within_days=30, max_results=5, region="")
    assert r.get("is_error") and "YOUTUBE_API_KEY" in r["content"][0]["text"]
    r = call("save_publish_package", title="x" * 120, description="d", tags=["a"], alt_titles=[])
    assert r.get("is_error")
