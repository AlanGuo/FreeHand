"""Full-screen Side integration tests, without an external model or terminal."""
import sys
import threading

import pytest
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console

from fakes import FakeResponses, call, say
from freehand import session, tui, ui
from repl_driver import wait_until

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS project sandbox")


class Screen(DummyOutput):
    width = 120

    def get_size(self):
        return Size(rows=32, columns=self.width)


def test_side_live(tmp_path, monkeypatch):
    release = threading.Event()

    def hold(request):
        release.wait(15)
        return [say("main completed")]

    srv = FakeResponses([hold, [call("bash", 1, command="echo hello; touch blocked")], [say("side completed")],
                         [say("second answer")], [say("after sync")], [say("main followup")]])
    try:
        monkeypatch.setenv("OPENAI_API_KEY", "local-test")
        session.save_setting("api_base", srv.url)
        project = tmp_path / "project"
        project.mkdir()
        d = session.create(project, interactive=True)
        output = Screen()
        with create_pipe_input() as pipe:
            app = ui.Interactive(d, project, console=Console(file=tui.ScreenLog(), width=120),
                                 pt_input=pipe, pt_output=output)
            thread = threading.Thread(target=app.run, daemon=True)
            thread.start()

            def until(test):
                wait_until(test, timeout=5, what="side UI")

            def send(text):
                pipe.send_text(text + "\r")

            try:
                until(lambda: app.prompt and app.prompt.app.is_running)
                send("main task")
                until(lambda: len(srv.requests) == 1)
                send("/side why")
                until(lambda: app.side and app.side.turns_started and not app.side.busy)
                side = app.side
                assert app.busy and app.prompt.active is side.prompt
                assert "main task" in str(srv.requests[1]["input"])
                assert "why" in str(srv.requests[1]["input"])
                assert "reference" in srv.requests[1]["instructions"]
                assert "hello" in str(srv.requests[2]["input"]) and not (project / "blocked").exists()
                assert "side completed" in str(side.agent.items)
                until(lambda: 50 < side.log.width < 65 and 50 < app.log.width < 65)
                def screen():
                    view = app.prompt.app.renderer.last_rendered_screen
                    return "\n".join("".join(view.data_buffer[y][x].char for x in range(output.width))
                                     for y in range(view.height))

                until(lambda: "Main running" in screen() and "side completed" in screen())
                # SGR coordinates are one-based. Drag across the log and input, including a redraw mid-drag.
                divider = app.prompt.divider
                pipe.send_text("\x1b[<0;60;2M\x1b[<32;76;30M")
                until(lambda: divider.saved is not None and screen().splitlines()[1][75] == "│")
                assert (app.log.width, side.log.width) == (58, 59)
                pipe.send_text("\x1b[<32;1;3M")
                until(lambda: screen().splitlines()[1][40] == "│")
                assert (app.log.width, side.log.width) == (58, 59)
                pipe.send_text("\x1b[<32;120;3M")
                until(lambda: screen().splitlines()[1][79] == "│")
                assert (app.log.width, side.log.width) == (58, 59)
                pipe.send_text("\x1b[<0;73;4m")
                until(lambda: divider.saved is None and app.log.width == 71 and side.log.width == 46)
                assert app.prompt.active is side.prompt and app.log.sel is None and side.log.sel is None
                output.width = 160
                until(lambda: app.log.width == 95 and side.log.width == 62)
                output.width = 70
                until(lambda: side.log.width == 69)
                output.width = 120
                until(lambda: app.log.width == 71 and side.log.width == 46)
                pipe.send_text("\x1b[<0;73;2M\x1b[<0;73;2m" * 2)
                until(lambda: app.log.width == 58 and side.log.width == 59)
                assert app.prompt.active is side.prompt
                assert "why" not in str(app.prompt.buffer.history.get_strings())
                pipe.send_text("\x1b[<0;4;2M\x1b[<0;4;2m")
                until(lambda: app.prompt.active is app.prompt)
                pipe.send_text("\x1b[<0;72;2M\x1b[<0;72;2m")
                until(lambda: app.prompt.active is side.prompt)
                # Shift-click in each pane extends its own previous click, even after focus changes.
                main_copies, side_copies = [], []
                app.log.on_copy, side.log.on_copy = main_copies.append, side_copies.append

                def click_word(word, index, shift=False):
                    y, line = next((y, line) for y, line in enumerate(screen().splitlines(), 1) if word in line)
                    pos = f"{4 if shift else 0};{line.index(word) + index + 1};{y}"
                    pipe.send_text(f"\x1b[<{pos}M\x1b[<{pos}m")

                click_word("main task", 0)
                click_word("side completed", 0)
                click_word("main task", 3, shift=True)
                click_word("side completed", 3, shift=True)
                until(lambda: main_copies == ["main"] and side_copies == ["side"])
                pipe.send_text("right\x1bsleft")
                until(lambda: app.prompt.buffer.text == "left")
                assert side.prompt.buffer.text == "right"
                pipe.send_text("\x1bs\r")
                until(lambda: side.turns_started == 2 and not side.busy)
                assert "side completed" in str(srv.requests[3]["input"])
                release.set()
                until(lambda: not app.busy)
                assert "side completed" not in str(app.agent.items)
                assert "main completed" not in str(side.agent.items)
                send("/side sync")
                until(lambda: "main completed" in str(side.agent.items))
                send("follow up")
                until(lambda: side.turns_started == 3 and not side.busy)
                assert "main completed" in str(srv.requests[4]["input"])
                pipe.send_text("\x1b[<0;60;2M\x1b[<32;70;2M\x1b[<0;70;2m")
                until(lambda: app.log.width == 68 and side.log.width == 49)
                output.width = 70
                until(lambda: side.log.width == 69)
                pipe.send_text("\x1bs")
                until(lambda: app.log.width == 69)
                pipe.send_text("\x1bs")
                until(lambda: app.prompt.active is side.prompt)
                pipe.send_text("\x1b")
                until(lambda: app.prompt.split is None)
                assert app.side is side and app.prompt.buffer.text == "left"
                output.width = 120
                pipe.send_text("\x1bs")
                until(lambda: app.prompt.active is side.prompt)
                until(lambda: app.log.width == 68 and side.log.width == 49)
                send("/side close")
                until(lambda: app.side is None)
                assert not side.dir.exists()
                assert app.prompt.buffer.text == "left"
                send(" again")
                until(lambda: app.turns_started == 2 and not app.busy)
                assert "left again" in str(srv.requests[5]["input"])
                assert "side completed" not in str(srv.requests[5]["input"])
                assert "why" not in (d / "transcript.json").read_text()
            finally:
                release.set()
                if app.prompt and app.prompt.app.is_running:
                    app.prompt.app.loop.call_soon_threadsafe(lambda: app.prompt.app.exit(exception=EOFError()))
                thread.join(5)
    finally:
        srv.close()


def test_close_running_side_pairs_tools_and_leaves_main_alone(tmp_path, monkeypatch):
    srv = FakeResponses([[call("bash", 2, command="sleep 15")]])
    try:
        monkeypatch.setenv("OPENAI_API_KEY", "local-test")
        session.save_setting("api_base", srv.url)
        project = tmp_path / "project"
        project.mkdir()
        with create_pipe_input() as pipe:
            main = ui.Interactive(session.create(project, interactive=True), project, pt_input=pipe,
                                  pt_output=Screen(), console=Console(file=tui.ScreenLog(), width=120))
            main.prompt = main.make_prompt()
            main.handle("/side")
            assert main.side is None
            main.agent.add_user_context("main work")
            main.agent.items.append(call("bash", 1, command="pending"))
            main.busy = True
            try:
                main.handle("/side explain")
                side = main.side
                wait_until(lambda: side.agent._proc is not None, timeout=5)
                assert "Still running in Main" in str(srv.requests[0]["input"])
                assert "Still running in Main" not in str(main.agent.items)
                side.handle("/side close")
                wait_until(lambda: not side.dir.exists(), timeout=5)
                assert main.side is None and main.busy and not main.stopping
                assert not main.agent._cancel.is_set()
            finally:
                main.close_side()
                main.status_cmd.close()
    finally:
        srv.close()
