from types import SimpleNamespace
from unittest.mock import Mock, patch
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from freehand import session, tui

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
