"""Offline checks for the CLI token monitor."""
import json
import time
from io import StringIO
from unittest.mock import Mock

from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console

from freehand import session, tui, ui, usage


def record(folder, *events):
    path = folder / "log" / "journal.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as stream:
        for event in events:
            stream.write(json.dumps({"ts": time.time(), **event}) + "\n")


def call(n, inputs, cached, output, reasoning=0):
    return dict(kind="model_call", request=n, turn=n, input_tokens=inputs, cached_tokens=cached,
                output_tokens=output, reasoning_tokens=reasoning)


def render(table):
    stream = StringIO()
    Console(file=stream, width=100, force_terminal=False).print(table)
    return stream.getvalue()


def test_turn_boundaries_and_steered_continuations(tmp_path):
    record(tmp_path, dict(kind="user"), call(1, 100, 0, 20), dict(kind="user"), call(2, 200, 120, 8))
    monitor = usage.Monitor(tmp_path)
    record(tmp_path, dict(kind="user", queued=True, steered=True), call(2, 210, 200, 4, 3),
           dict(kind="user", context_only=True), call(3, 250, 200, 50, 20))
    monitor.refresh()
    monitor.refresh()
    assert monitor.turn == usage.Tokens(2, 660, 520, 62, 23)
    assert monitor.total == usage.Tokens(3, 760, 520, 82, 23)
    assert monitor.turn.hit == "79%" and monitor.turn.uncached == 140
    assert monitor.recent[-2][1] == usage.Tokens(1, 410, 320, 12, 3)
    assert "Reasoning" in render(monitor.details("Main"))
    assert usage.Monitor(tmp_path).turn == monitor.turn


def test_today_excludes_yesterday_and_fork_copies(tmp_path):
    main = tmp_path / "main"
    record(main, {"ts": time.time() - 172800, **call(1, 500, 400, 10)}, call(2, 120, 100, 9))
    branch = tmp_path / "branch"
    (branch / "log").mkdir(parents=True)
    (branch / "log/journal.jsonl").write_bytes((main / "log/journal.jsonl").read_bytes())
    record(branch, call(3, 60, 30, 1))
    record(main / ".state/side", call(1, 40, 20, 5), call(1, 50, 40, 2))
    rows = [line.split() for line in render(usage.today(tmp_path)).splitlines()]
    assert ["Requests", "2", "1", "3"] in rows
    assert ["Input", "180", "90", "270"] in rows
    assert ["Uncached", "50", "30", "80"] in rows
    assert ["Output", "10", "7", "17"] in rows


def test_usage_commands_and_footer_do_not_submit(tmp_path, monkeypatch):
    class Screen(DummyOutput):
        def get_size(self):
            return Size(rows=30, columns=140)

    folder = session.create(tmp_path, interactive=True)
    with create_pipe_input() as pipe:
        app = ui.Interactive(folder, tmp_path, console=Console(file=tui.ScreenLog(), width=140),
                             pt_input=pipe, pt_output=Screen())
        try:
            app.prompt = app.make_prompt()
            monkeypatch.setattr(app.agent, "submit", Mock(side_effect=AssertionError))
            record(folder, dict(kind="user"), call(1, 120000, 10000, 500))
            app.handle("/usage")
            app.handle("/usage today")
            assert not app.turns_started
            shown = " ".join(app.log.plain(i) for i in range(len(app.log.lines)))
            assert "Last turn" in shown and "Recent" in shown and "Total" in shown
            app.plan_mode = True
            frags = app.prompt._footer()
            text = "".join(t for _, t in frags)
            assert "Plan" in text and "↑110.0K ↓500" in text and "cache 8%" in text
            assert any(style == "class:warn" and "cache" in t for style, t in frags)
            app.prompt.flash("Copied", 2)
            assert "Copied" in "".join(t for _, t in app.prompt._footer())
        finally:
            app.status_cmd.close()
