import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console
from freehand import session, tui, ui

cfg = {"reasoning_effort": "medium"}
host = SimpleNamespace(busy=False, agent=SimpleNamespace(cfg=cfg), activity=lambda: [],
                       footer_parts=lambda: ("test", None, ""), palette={},
                       set_config=Mock(side_effect=lambda k, v: cfg.update({k:v})))
with create_pipe_input() as pipe, patch.object(session, "model_efforts", return_value=["low","medium","high"]) as levels:
    area = tui.InputArea(host, commands={}, files=None, history=InMemoryHistory(), style=None,
                         input=pipe, output=DummyOutput())
    def test(key, expected):
        pipe.send_text("\x1b[1;2" + key + "\r")
        assert area.read("draft") == "draft"
        assert cfg["reasoning_effort"] == expected, cfg
    test("A", "high")
    test("A", "low")
    test("B", "high")
    test("B", "medium")
    host.busy = True
    test("A", "medium")
    host.busy = False
    levels.return_value = []
    test("B", "medium")
    assert host.set_config.call_count == 4
    print("Shift Up/Down OK")
    host.busy = True
    host.deferred = []
    def enqueue(text):
        host.deferred.append(text)
        return True
    host.defer_message = enqueue
    host.take_back = host.deferred.pop
    pipe.send_text("\t\x1b[A\x1b[A edited\r")
    assert area.read("queued") == "queued edited" and not host.deferred
    host.busy = False
    pipe.send_text("\t")
    assert area.read("idle") == "idle"
    print("Tab queue and edit OK")
    host.plan_mode = True
    assert "test · Plan" in "".join(text for _, text in area._footer())
    area.flash("Copied 15 characters")
    with patch.object(area, "_width", return_value=20):
        assert ("class:accent.bold", "Plan") in area._footer()

# Exercise the installed Bash tool against a disposable non-Git project, with no model call.
with TemporaryDirectory() as tmp, patch.dict(os.environ, FREEHAND_HOME=str(Path(tmp) / "home")):
    project = Path(tmp).resolve() / "project"
    project.mkdir()
    agent = ui.Agent(session.create(project, interactive=True))
    agent.start()
    original = agent.prompt
    with ui.plan_turn(agent):
        result = agent.tool_bash({"command": "touch blocked; echo ok > ../cache"}, 1)
        assert not (project / "blocked").exists(), result
        assert (project.parent / "cache").read_text().strip() == "ok", result
    assert agent.prompt == original
    result = agent.tool_bash({"command": "touch allowed"}, 2)
    assert (project / "allowed").exists(), result
    output = StringIO()
    renderer = ui.Renderer(Console(file=output, width=80), live=True, draw_spinner=False)
    renderer.write("<proposed_plan>\n# Plan\n\n1. Read the code\n</proposed_plan>", "text")
    renderer.close_line()
    assert "Proposed Plan" in output.getvalue() and "Shift+Tab or /plan" in output.getvalue()
    print("Plan mode OK")
