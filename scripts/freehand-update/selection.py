from freehand.tui import LogControl, ScreenLog
from prompt_toolkit.data_structures import Point
from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType as E

for text, start, end, expected in [
    ("1234Stable", 8, 9, "le"), ("中文Stable", 6, 7, "le"), ("中文测试", 3, 2, "测试")
]:
    log = ScreenLog()
    log.write(text)
    control = LogControl(log)
    control.create_content(80, 10)
    for kind, x in [(E.MOUSE_DOWN, start), (E.MOUSE_MOVE, end)]:
        control.mouse_handler(MouseEvent(Point(x, 0), kind, MouseButton.LEFT, frozenset()))
    lit = "".join(t for style, t in log.view(10)[0] if "reverse" in style)
    assert log.selected() == expected and lit == expected
