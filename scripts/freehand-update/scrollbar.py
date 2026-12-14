from prompt_toolkit.application import Application
from prompt_toolkit.application.current import get_app, set_app
from prompt_toolkit.data_structures import Point
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.layout import Layout
from prompt_toolkit.layout.mouse_handlers import MouseHandlers
from prompt_toolkit.layout.screen import Screen, WritePosition
from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType as E
from prompt_toolkit.output import DummyOutput
from freehand.tui import ScreenLog

log = ScreenLog()
log.write("中文 Stable\n" * 100)
pane = log.window()
if not hasattr(pane, "children"):
    raise SystemExit(10)
copies = []
log.on_copy = copies.append


def draw(h=10):
    screen = Screen()
    pane.write_to_screen(screen, handlers, WritePosition(0, 0, 70, h), "", True, None)
    return "".join(screen.data_buffer[y][69].char for y in range(h))


def mouse(kind, y, x=69):
    handlers.mouse_handlers[y][x](MouseEvent(Point(x, y), kind, MouseButton.LEFT, frozenset()))


with create_pipe_input() as pipe, set_app(Application(layout=Layout(pane), input=pipe, output=DummyOutput())):
    get_app().layout.update_parents_relations()
    handlers = MouseHandlers()
    assert draw().isspace()
    log.scroll(90)
    assert draw() == "█" + "│" * 9
    assert log.view(10)[-1] == [("class:dim", "  ↓ 90 newer lines · scroll down, PgDn or End")]
    mouse(E.MOUSE_DOWN, 6)
    mouse(E.MOUSE_UP, 6)
    assert log.offset == 82
    draw()
    mouse(E.MOUSE_DOWN, 1)
    mouse(E.MOUSE_MOVE, 5, 60)
    assert draw().index("█") == 5
    mouse(E.MOUSE_MOVE, 9)
    mouse(E.MOUSE_UP, 9)
    assert draw().isspace() and log.offset == 0 and not copies
    mouse(E.SCROLL_UP, 5)
    assert log.offset == 3
    assert draw(20).count("█") == 4
    mouse(E.MOUSE_DOWN, 2, 5)
    mouse(E.MOUSE_MOVE, 2, 10)
    mouse(E.MOUSE_UP, 2, 10)
    assert copies == ["Stable"]
    log.bottom()
    assert draw(105).isspace()
    log.write("more\n" * 10000)
    log.scroll(1)
    assert draw().index("█") == 8
    mouse(E.MOUSE_DOWN, 8)
    mouse(E.MOUSE_MOVE, 9)
    mouse(E.MOUSE_UP, 9)
    assert draw().isspace() and log.offset == 0 and copies == ["Stable"]
