"""Exercise Main/Side's composer bindings with a real prompt_toolkit input stream."""
import pytest
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input

from freehand import tui
from test_tui_fixes import Sized, host

UP, DOWN, LEFT = "\x1b[A", "\x1b[B", "\x1b[D"


@pytest.mark.parametrize("draft,keys,expected", [
    ("draft", LEFT + UP + DOWN, "drafXt"),
    ("abcd\nx\nwxyz", UP + UP + UP, "abcdX\nx\nwxyz"),
    ("abcd\nx\nwxyz", UP + DOWN + DOWN, "abcd\nx\nwxyzX"),
    ("中文" * 6 + "ab", UP, "中X文" + "中文" * 5 + "ab"),
    ("中文" * 6 + "ab", UP + DOWN, "中文" * 6 + "abX"),
    ("a" * 23 + "中", UP, "a" * 2 + "X" + "a" * 21 + "中"),
    ("a" * 24, UP, "X" + "a" * 24),
    ("a" * 24 + "\nxy", UP, "a" * 24 + "X\nxy"),
    ("!abc\n123", UP, "!abcX\n123"),
    ("", UP + LEFT + UP, "recenXt"),
    ("", UP + UP + DOWN + "!" + UP, "recent!X"),
    ("", UP + UP + DOWN + DOWN, "X"),
])
def test_draft_arrows(draft, keys, expected):
    with create_pipe_input() as pipe:
        area = tui.InputArea(host(footer_parts=lambda: ("m", None, "")), commands={}, files=None,
                             history=InMemoryHistory(["older", "recent"]), style=None,
                             input=pipe, output=Sized(26))
        async def send():
            area.buffer.load_history_if_not_yet_loaded()
            await area.buffer._load_history_task
            pipe.send_text(keys + "X\r")
        area.app.pre_run_callables.append(lambda: area.app.create_background_task(send()))
        assert area.read(draft) == expected
