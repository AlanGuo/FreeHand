"""Verify the installed split view and Side sandbox without making model requests."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console

from freehand import session, tui, ui

with (TemporaryDirectory() as tmp, patch.dict(os.environ, FREEHAND_HOME=str(Path(tmp) / "home")),
      create_pipe_input() as pipe):
    project = Path(tmp).resolve() / "project"
    project.mkdir()
    main = ui.Interactive(session.create(project, interactive=True), project,
                          console=Console(file=tui.ScreenLog()), pt_input=pipe, pt_output=DummyOutput())
    main.prompt = main.make_prompt()
    main.agent.add_user_context("main snapshot")
    main.handle("/side")
    side = main.side
    assert side and main.prompt.active is side.prompt and main.prompt.split is not None
    assert side.agent.h != main.agent.h and "main snapshot" in str(side.agent.items)
    main.agent.add_user_context("new context")
    assert "new context" not in str(side.agent.items)
    side.handle("/side sync")
    assert "new context" in str(side.agent.items)
    result = side.agent.tool_bash({"command": "echo ok; touch blocked"}, 1)
    assert "ok" in result and not (project / "blocked").exists(), result
    side.agent.journal("model_call", request=1, input_tokens=200, cached_tokens=150, output_tokens=20)
    side.handle("/usage")
    main.handle("/usage today")
    assert side.usage.turn.uncached == 50 and not main.usage.total.requests
    assert not main.turns_started and not side.turns_started
    assert any("Total" in main.log.plain(i) for i in range(len(main.log.lines)))
    side.handle("/side close")
    assert main.side is None and main.prompt.active is main.prompt and side.dir.exists()
    main.handle("/side")
    assert main.side.resumed and "new context" in str(main.side.agent.items)
    main.side.handle("/side clear")
    assert main.side is None and not side.dir.exists()
    main.status_cmd.close()
    print("Side OK")
