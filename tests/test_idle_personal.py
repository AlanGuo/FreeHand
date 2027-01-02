"""Exercise the real prompt event loop without a terminal or model."""
import asyncio

from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.input import create_pipe_input

from freehand import tui
from test_tui_fixes import Sized, host, plain


def test_idle_redraws_only_on_input_animation_or_flash_expiry():
    async def exercise(pipe):
        owner = host(footer_parts=lambda: ("m", None, ""))
        area = tui.InputArea(owner, commands={}, files=None, history=InMemoryHistory(), style=None,
                             input=pipe, output=Sized(120), log=tui.ScreenLog())
        app = area.app
        frames = asyncio.Queue()
        app.after_render += lambda _: frames.put_nowait(plain(area._footer()))

        async def until(condition):
            while not condition(await asyncio.wait_for(frames.get(), 2)):
                pass

        async def idle():
            await asyncio.sleep(0.1)
            count = app.render_counter
            await asyncio.sleep(0.35)
            assert app.render_counter == count
            assert area._redraw is None

        task = asyncio.create_task(app.run_async())
        try:
            await asyncio.wait_for(frames.get(), 2)
            await idle()
            pipe.send_text("x")
            await until(lambda _: area.buffer.text == "x")
            area.flash("temporary", 0.2)
            await until(lambda footer: "temporary" in footer)
            await until(lambda footer: "temporary" not in footer)
            await idle()
            owner.busy = True
            app.invalidate()
            count = app.render_counter
            await until(lambda _: app.render_counter >= count + 3)
            owner.busy = False
            app.invalidate()
            await idle()
        finally:
            if not task.done():
                app.exit(result="")
            await task

    with create_pipe_input() as pipe:
        asyncio.run(exercise(pipe))
