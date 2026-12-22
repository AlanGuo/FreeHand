from freehand.tui import LogControl, ScreenLog
from prompt_toolkit.data_structures import Point
from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType as E, MouseModifier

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

log = ScreenLog()
log.write("中文Stable\n第二行\n第三行\n第四行")
copied = []
log.on_copy = copied.append
control = LogControl(log)
log.scroll(10)
for point, mods in [(Point(2, 0), frozenset()), (Point(1, 1), frozenset({MouseModifier.SHIFT}))]:
    control.create_content(80, 2)
    for kind in (E.MOUSE_DOWN, E.MOUSE_UP):
        control.mouse_handler(MouseEvent(point, kind, MouseButton.LEFT, mods))
    log.bottom()
assert copied == ["Stable\n第二行\n第三行\n第四"]
