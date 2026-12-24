"""Drive the actual terminal bindings against a local Responses service."""
import threading

from fakes import FakeResponses, call, say
from freehand import session
from repl_driver import Driver, wait_until


def test_tab_queues_separate_turns_and_up_edits_without_steering(tmp_path):
    release = threading.Event()

    def hold(body):
        release.wait(12)
        return [call("bash", 1, command="echo local")]

    srv = FakeResponses([hold, [say("original complete")], [say("first complete")], [say("second complete")]])
    try:
        session.save_setting("api_base", srv.url)
        drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
        app = drv.app
        buf = app.prompt.buffer
        drv.send("start now\t")
        wait_until(lambda: len(srv.requests) == 1)
        drv.send("/usag\t")
        wait_until(lambda: buf.text.startswith("/usage"), timeout=3)
        assert not app.deferred
        drv.send("\x15")
        wait_until(lambda: not buf.text, timeout=3)
        drv.send("later one\tlater typo\t")
        wait_until(lambda: len(app.deferred) == 2)
        assert "queued" in "".join(t for _, t in app.activity())
        drv.send("\x1b[A")
        wait_until(lambda: buf.text == "later typo")
        assert len(app.deferred) == 1
        drv.send("\x7f" * 4 + "two\t")
        wait_until(lambda: [item.draft for item in app.deferred] == ["later one", "later two"])
        assert len(srv.requests) == 1 and not app.agent.take_inbox()
        drv.send("do now\r")
        wait_until(lambda: app.queued == ["do now"])
        release.set()
        drv.wait_idle()
        assert len(srv.requests) == 4
        inputs = [str(r["input"]) for r in srv.requests]
        assert "do now" in inputs[1] and "later one" not in inputs[1] and "later two" not in inputs[1]
        assert "original complete" in inputs[2] and "later one" in inputs[2] and "later two" not in inputs[2]
        assert "first complete" in inputs[3] and inputs[3].count("later two") == 1
        assert "later typo" not in str(inputs)
        assert not app.deferred and app.turns_started == 3
        drv.quit()
    finally:
        release.set()
        srv.close()


def test_interrupt_returns_tab_queue_before_partial_draft(tmp_path):
    srv = FakeResponses([[call("bash", 1, command="echo ready > ready; sleep 30")]])
    try:
        session.save_setting("api_base", srv.url)
        drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
        buf = drv.app.prompt.buffer
        drv.send("start\r")
        wait_until(lambda: (tmp_path / "ready").exists())
        drv.send("first\tsecond\tdraft")
        wait_until(lambda: len(drv.app.deferred) == 2 and buf.text == "draft")
        drv.send("\x1b")
        drv.wait_idle()
        wait_until(lambda: buf.text == "first\n\nsecond\n\ndraft", timeout=3)
        assert not drv.app.deferred and len(srv.requests) == 1
        drv.send("\x03")
        wait_until(lambda: not buf.text)
        drv.quit()
    finally:
        srv.close()


def test_failed_turn_never_runs_tab_queue(tmp_path, monkeypatch):
    release = threading.Event()
    session.save_setting("api_base", "http://127.0.0.1:9")
    drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
    calls = []

    def fail(text, images):
        calls.append(text)
        release.wait(10)
        return False

    monkeypatch.setattr(drv.app, "send", fail)
    try:
        drv.send("start\r")
        wait_until(lambda: calls)
        drv.send("later\t")
        wait_until(lambda: drv.app.deferred)
        release.set()
        drv.wait_idle()
        wait_until(lambda: drv.app.prompt.buffer.text == "later", timeout=3)
        assert calls == ["start"] and not drv.app.deferred
        drv.send("\x03")
        wait_until(lambda: not drv.app.prompt.buffer.text)
        drv.quit()
    finally:
        release.set()
