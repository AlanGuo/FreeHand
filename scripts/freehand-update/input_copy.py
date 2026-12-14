import asyncio
from unittest.mock import Mock, patch
from prompt_toolkit.application.current import set_app
from prompt_toolkit.data_structures import Point
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType as E
from prompt_toolkit.output import DummyOutput
from freehand import tui


async def test():
    with create_pipe_input() as pipe, patch.object(tui, "copy_to_clipboard") as copy:
        area = tui.InputArea(Mock(busy=False), commands={}, files=None, history=InMemoryHistory(),
                             style=None, input=pipe, output=DummyOutput(), log=tui.ScreenLog())
        with set_app(area.app):
            control = area.input_window.content
            draft = "中文 Stable\n第二行"
            area.buffer.text = draft
            control.create_content(80, 4)

            def mouse(kind, x, y=0):
                control.mouse_handler(MouseEvent(Point(x, y), kind, MouseButton.LEFT, frozenset()))

            mouse(E.MOUSE_DOWN, 3)
            mouse(E.MOUSE_MOVE, 9)
            copy.assert_not_called()
            mouse(E.MOUSE_UP, 9)
            if not copy.called:
                raise SystemExit(10)
            copy.assert_called_once_with("Stable", area.app.output)
            assert area.buffer.selection_state and area.buffer.text == draft
            copy.reset_mock()
            control._last_click_timestamp = None
            mouse(E.MOUSE_DOWN, 2, 1)
            mouse(E.MOUSE_MOVE, 0)
            mouse(E.MOUSE_UP, 0)
            copy.assert_called_once_with("中文 Stable\n第二", area.app.output)
            copy.reset_mock()
            control._last_click_timestamp = None
            mouse(E.MOUSE_DOWN, 5)
            mouse(E.MOUSE_UP, 5)
            copy.assert_not_called()
            mouse(E.MOUSE_DOWN, 5)
            mouse(E.MOUSE_UP, 5)
            copy.assert_called_once_with("Stable", area.app.output)
            assert area.buffer.text == draft


asyncio.run(test())
