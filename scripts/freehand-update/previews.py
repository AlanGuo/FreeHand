import base64
import os
import re
from io import BytesIO, StringIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from prompt_toolkit.data_structures import Size
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output.vt100 import Vt100_Output

from freehand import tui

if not hasattr(tui, "ImagePreviews"):
    raise SystemExit(10)

png = BytesIO()
Image.new("RGB", (200, 100), "red").save(png, "PNG")
images = {1: ("clipboard", png.getvalue()), 2: ("second", png.getvalue()), 3: ("broken", b"bad")}
host = SimpleNamespace(busy=False, images=images, activity=lambda: [], footer_parts=lambda: ("m", None, ""))


def check(env, native):
    stream = StringIO()
    output = Vt100_Output(stream, lambda: Size(24, 80), enable_cpr=False)
    with patch.dict(os.environ, env, clear=True), create_pipe_input() as pipe:
        area = tui.InputArea(host, commands={}, files=None, history=InMemoryHistory(), style=None,
                             input=pipe, output=output, log=tui.ScreenLog())
        preview = area.previews
        assert preview.kitty == native
        draft = "[Image #2] text [Image #1]"
        pipe.send_text("\r")
        assert area.read(draft) == draft
        raw = stream.getvalue()
        if native:
            assert raw.count("a=T,") == raw.count("a=d,d=I,") == 2
            encoded = re.search(r"m=0;([^\x1b]+)", raw).group(1)
            tile = Image.open(BytesIO(base64.b64decode(encoded)))
            assert tile.size == (96, 96) and tile.getpixel((48, 48))[:3] == (255, 0, 0)
            assert tile.getpixel((48, 5))[:3] != (255, 0, 0)
        else:
            assert "\x1b_G" not in raw and "▀" in raw
        assert not preview.placed and not preview.fragments
        area.buffer.reset(tui.Document("[Image #2] [Image #2] [Image #1]"))
        preview.prepare(area.app)
        assert list(preview.tiles) == [2, 1]
        area.buffer.reset(tui.Document("[Image #1] [Image #2]"))
        preview.prepare(area.app)
        assert list(preview.tiles) == [1, 2]
        area.buffer.reset(tui.Document("[Image #3]"))
        preview.prepare(area.app)
        assert list(preview.tiles) == [3] and preview.tiles[3][1] is None
        area.buffer.reset(tui.Document("only text"))
        preview.prepare(area.app)
        assert not preview.fragments and images[1][1] == png.getvalue()


check({"TERM_PROGRAM": "ghostty"}, True)
check({"TERM": "xterm-rex"}, True)
check({"ORCA_IMAGE_PROTOCOL": "kitty"}, True)
check({"TERM_PROGRAM": "Apple_Terminal"}, False)
check({"TERM": "xterm-256color"}, False)


# Exercise the paste key and multi-chunk Kitty transfers without touching the system clipboard.
noise = BytesIO()
Image.effect_noise((180, 180), 80).save(noise, "PNG")
images[4] = ("clipboard", noise.getvalue())
host.paste_image = lambda: "[Image #4] "
stream = StringIO()
with patch.dict(os.environ, {"TERM_PROGRAM": "rex"}, clear=True), create_pipe_input() as pipe:
    area = tui.InputArea(host, commands={}, files=None, history=InMemoryHistory(), style=None, input=pipe,
                         output=Vt100_Output(stream, lambda: Size(24, 80), enable_cpr=False), log=tui.ScreenLog())

    def paste_then_send(app):
        if not app.is_done:
            pipe.send_text("\r" if area.buffer.text else "\x16")

    area.app.after_render += paste_then_send
    assert area.read() == "[Image #4] "
    chunks = re.findall(r"m=[01];([A-Za-z0-9+/=]+)\x1b", stream.getvalue())
    assert len(chunks) > 1 and all(len(c) <= 4096 for c in chunks)
    Image.open(BytesIO(base64.b64decode("".join(chunks)))).verify()
    assert stream.getvalue().count("a=d,d=I,") == 1
