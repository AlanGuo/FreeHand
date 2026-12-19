"""Personal macOS CLI mode, using a scripted local model and a disposable project."""
import subprocess
import sys

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from fakes import FakeResponses, call, say
from freehand import session, ui


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox")
def test_plan_project_and_switch(tmp_path):
    root = tmp_path / 'project "测试"'
    work = root / "src"
    work.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    file = root / "original"
    file.write_text("unchanged")
    (tmp_path / "alias").symlink_to(file)
    command = """
cat ../original
echo changed > ../original
touch new
mv ../original ../renamed
rm ../original
/bin/sh -c 'echo indirect > ../../alias'
echo cached > ../../cache
"""
    srv = FakeResponses([[call("bash", 1, command=command)], [say("Plan ready")],
                         [call("bash", 2, command="touch new")], [say("Done")]])
    try:
        session.save_setting("api_base", srv.url)
        with create_pipe_input() as pipe:
            app = ui.Interactive(session.create(work, interactive=True), work, pt_input=pipe, pt_output=DummyOutput())
            original = app.agent.prompt
            area = app.make_prompt()
            pipe.send_text("\x1b[Z\r")
            assert area.read("draft") == "draft"
            assert ("class:accent.bold", "Plan") in area._footer()
            assert (app.footer_parts()[0] + " · Plan") in "".join(t for _, t in area._footer())
            app.busy = True
            app.toggle_plan()
            assert app.plan_mode
            app.busy = False
            app.send("investigate")
            assert file.read_text() == "unchanged"
            assert not (work / "new").exists() and not (root / "renamed").exists()
            assert (tmp_path / "cache").read_text().strip() == "cached"
            assert "unchanged" in str(srv.requests[1]["input"])
            for request in srv.requests[:2]:
                instructions = request["instructions"]
                assert "Plan mode:" in instructions
                assert "exploring the project first" in instructions
                assert "Ask clarifying questions when important decisions or requirements remain unclear" in instructions
            assert app.agent.prompt == original and not app.agent.bash_prefix
            app.handle("/plan")
            assert not app.plan_mode
            app.send("implement")
            assert (work / "new").exists()
            assert srv.requests[2]["instructions"] == original
    finally:
        srv.close()


def test_plan_unavailable(tmp_path, monkeypatch):
    app = ui.Interactive(session.create(tmp_path, interactive=True), tmp_path, pt_output=DummyOutput())
    monkeypatch.setattr(ui, "SANDBOX", str(tmp_path / "missing"))
    assert "unavailable" in app.toggle_plan()
    assert not app.plan_mode


def test_proposal_card_stream_replay_and_literal_examples():
    from io import StringIO
    from rich.console import Console

    output = StringIO()
    renderer = ui.Renderer(Console(file=output, width=64), live=True, draw_spinner=False)
    proposal = ("<proposed_plan>\n# 方案\n\n1. 验证 $x^2$\n\n```text\n</proposed_plan>\n```\n"
                "检查完成\n</proposed_plan>")
    for char in proposal:
        renderer.write(char, "text")
    renderer.close_line()
    shown = output.getvalue()
    assert shown.count("Proposed Plan") == 1 and "Shift+Tab or /plan" in shown
    assert "方案" in shown and "验证 x²" in shown and "检查完成" in shown
    assert shown.count("</proposed_plan>") == 1 and "<proposed_plan>" not in shown
    renderer.replay({"kind": "assistant", "text": proposal})
    assert output.getvalue().count("Proposed Plan") == 2
    for text in ("~~~text\n" + proposal + "\n~~~", "<proposed_plan>\n未完稿", "<proposed_plan>\n</proposed_plan>"):
        renderer.replay({"kind": "assistant", "text": text})
    assert "未完稿" in output.getvalue() and output.getvalue().count("Proposed Plan") == 2


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox")
def test_chat_does_not_unlock_plan(tmp_path, monkeypatch):
    from io import StringIO
    from rich.console import Console

    project = tmp_path / "project"
    project.mkdir()
    srv = FakeResponses([[say("<proposed_plan>\n检查缓存\n</proposed_plan>")],
                         [call("bash", 1, command="touch blocked")], [say("Use Shift+Tab or /plan")],
                         [call("bash", 2, command="touch allowed")], [say("Done")]])
    try:
        session.save_setting("api_base", srv.url)
        output = StringIO()
        app = ui.Interactive(session.create(project, interactive=True), project,
                             console=Console(file=output, width=80), pt_output=DummyOutput())
        monkeypatch.setattr(app, "select", lambda *a, **kw: pytest.fail("unexpected menu"))
        monkeypatch.setattr(session, "credentials_problem", lambda cfg: None)
        app.handle("/plan")
        for text in ("请规划", "执行计划"):
            app.handle(text)
            app.worker.join(10)
            assert not app.busy and app.plan_mode
        assert "Proposed Plan" in output.getvalue()
        assert not (project / "blocked").exists()
        assert "Shift+Tab or /plan" in srv.requests[1]["instructions"]
        app.handle("/plan")
        app.handle("开始执行")
        app.worker.join(10)
        assert not app.plan_mode and (project / "allowed").exists()
        assert "<proposed_plan>" not in srv.requests[3]["instructions"]
    finally:
        srv.close()


def test_plan_footer_survives_menus_and_flashes(tmp_path, monkeypatch):
    from prompt_toolkit.data_structures import Size

    output = DummyOutput()
    monkeypatch.setattr(output, "get_size", lambda: Size(rows=32, columns=36))
    with create_pipe_input() as pipe:
        host = ui.Interactive(session.create(tmp_path, interactive=True), tmp_path, pt_input=pipe, pt_output=output)
        area = host.make_prompt()

        def capture(app):
            if not app.is_done:
                screen = app.renderer.last_rendered_screen
                rows = ["".join(screen.data_buffer[y][x].char for x in range(36)) for y in range(screen.height)]
                app.exit(result=rows)

        area.app.after_render += capture
        for state in ("empty", "flash", "menu", "help", "busy", "off"):
            host.plan_mode = state != "off"
            host.busy = state == "busy"
            area.buffer.text = {"empty": "", "menu": "/pl"}.get(state, "draft")
            area.buffer.cursor_position = len(area.buffer.text)
            area._text_changed()
            area.help = state == "help"
            area.flash_until = 0
            if state == "flash":
                area.flash("Copied 15 characters")
            rows = area.app.run()
            at = next(i for i, row in enumerate(rows) if row.startswith("› "))
            assert rows[at - 1] == "─" * 36
            footer = [line for line in rows if line.strip()][-1]
            assert ("Plan" in footer) == host.plan_mode
            if state == "flash":
                assert "Copied 15 characters" in footer
            if state != "empty":  # The placeholder may wrap.
                assert rows[at + 1] == "─" * 36
