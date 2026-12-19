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
            assert app.footer_parts()[0].startswith("Plan · ")
            app.busy = True
            app.toggle_plan()
            assert app.plan_mode
            app.busy = False
            app.send("investigate")
            assert file.read_text() == "unchanged"
            assert not (work / "new").exists() and not (root / "renamed").exists()
            assert (tmp_path / "cache").read_text().strip() == "cached"
            assert "unchanged" in str(srv.requests[1]["input"])
            assert all("Plan mode:" in r["instructions"] for r in srv.requests[:2])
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
