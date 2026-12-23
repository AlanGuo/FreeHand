"""A project-read-only conversation saved with its Main session."""
from __future__ import annotations

import hashlib
import json
import shutil
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from prompt_toolkit.history import InMemoryHistory
from rich.console import Console
from rich.text import Text

from freehand import inputs, session, tui
from freehand.runtime import imagefiles, providers
from freehand.runtime.agent import Cancelled, image_part
from freehand.ui import Interactive, PROJECT_PROFILE, SANDBOX

BOUNDARY = ("Side conversation. Everything before this boundary and any subsequent Main updates are reference "
            "material only. Do not continue the main task. Answer the user's side questions. The project is read-only. "
            "Do not change files or external state. Your answers are not sent to Main.")


def updates(items: list[dict[str, Any]], provider: str) -> str:
    """Sync visible text and tool activity without replaying calls, images or private reasoning."""
    lines = []
    for item in providers.convert(items, provider, providers.RESPONSES) or []:
        kind = item.get("type")
        if kind == "function_call":
            lines.append(f"Tool: {item.get('arguments', '')}")
        elif kind == "function_call_output":
            lines.append(f"Result: {item.get('output', '')}")
        elif item.get("role") in ("user", "assistant"):
            content = item.get("content", "")
            if isinstance(content, list):
                content = " ".join(p.get("text", "") for p in content if isinstance(p, dict))
            if content:
                lines.append(f"{item['role']}: {content}")
    return "\n".join(lines)


def checkpoint(items: list[dict[str, Any]]) -> list[Any]:
    """Remember the synced prefix across restarts without saving another copy of Main."""
    raw = json.dumps(items, sort_keys=True, ensure_ascii=False).encode()
    return [len(items), hashlib.sha256(raw).hexdigest()]


def side_dir(main: Path) -> Path:
    folder = main / ".state" / "side"
    if folder.is_symlink():
        raise ValueError("Side directory cannot be a symbolic link")
    return folder


def clear_side(main: Path) -> None:
    with session._file_lock(main, "side.lock"):
        folder = side_dir(main)
        if folder.exists():
            shutil.rmtree(folder)


class Side(Interactive):
    usage_label = "Side"

    def __init__(self, main: Interactive) -> None:
        self.main = main
        self.resources = ExitStack()
        try:
            # Keep another terminal from clearing or writing this Side while it is open.
            self.resources.enter_context(session._file_lock(main.dir, "side.lock"))
            folder = side_dir(main.dir)
            folder.mkdir(mode=0o700, exist_ok=True)
            if not (folder / "transcript.json").exists():
                for name in ("config.json", "prompt.md"):
                    shutil.copyfile(main.dir / name, folder / name)
            log = tui.ScreenLog(on_change=main.refresh)
            console = Console(file=log, force_terminal=True, color_system=main.c.color_system, highlight=False)
            super().__init__(folder, main.cwd, console=console, pt_input=main.pt_input, pt_output=main.pt_output)
            self.renderer.set_theme(main.renderer.theme)
            root = session.project_key(Path(self.agent.cfg["workdir"]))
            self.agent.bash_prefix = [SANDBOX, "-D", f"PROJECT={root}", "-D",
                                      f"MAIN={main.dir.resolve()}", "-p",
                                      PROJECT_PROFILE + '(deny file-write* (subpath (param "MAIN")))']
            self.agent.prompt += "\n\n" + BOUNDARY
            if self.resumed:
                self.replay(resumed=False)
            else:
                # A tool can still be running. Pair its call only in this private copy.
                items = deepcopy(main.agent.items[:])
                self.agent.meta["side_checkpoint"] = checkpoint(items)
                snapshot = SimpleNamespace(items=items, h=main.dir)
                self.agent.items = imagefiles.outgoing(snapshot, self.agent.provider.name)
                self.agent.provider.pair_calls(self.agent.items, "Still running in Main at the time of the snapshot.")
                self.agent.items.append(self.agent.provider.note(BOUNDARY))
                self.agent.save_transcript()
                self.agent.save_meta()
            self.renderer.notice("Side · read-only · /side sync · /side close saves · /side clear deletes", "dim")
            commands = {"/side": "sync · close · clear", "/usage": "Side tokens · /usage today for both"}
            self.prompt = tui.InputArea(self, commands=commands,
                                        files=inputs.FileIndex(self.cwd), history=InMemoryHistory(),
                                        style=self.style, log=self.log, parent=main.prompt)
            self.prompt.bar_kind = main.prompt.bar_kind
        except Exception:
            if hasattr(self, "status_cmd"):
                self.status_cmd.close()
            self.resources.close()
            raise

    def sync_main(self) -> None:
        if self.busy:
            self.flash("Wait for Side to finish before syncing")
            return
        if self.agent.provider.name != self.main.agent.provider.name:
            self.flash("Main changed providers. /side clear deletes this chat so you can start a new one.")
            return
        items = deepcopy(self.main.agent.items[:])
        # A rewind or compaction can replace the prefix.
        saved = self.agent.meta.get("side_checkpoint", [0, ""])
        start = saved[0] if checkpoint(items[:saved[0]]) == saved else 0
        text = updates(items[start:], self.agent.provider.name)
        if text:
            self.agent.add_user_context("[Main update for reference only]\n" + text)
        self.agent.meta["side_checkpoint"] = checkpoint(items)
        self.agent.save_meta()
        self.renderer.notice("Main updates added to Side" if text else "No new Main messages")

    def footer_parts(self) -> tuple[str, float | None, str]:
        head, level, tail = super().footer_parts()
        return "Side · " + head, level, tail

    def set_config(self, key: str, value: Any) -> None:
        self.set_session_config(key, value)

    def toggle_plan(self) -> str:
        return "Side is always project read-only"

    def handle(self, text: str) -> None:
        command = text.strip()
        if command.split()[:1] == ["/usage"]:
            super().handle(command)
        elif command in ("/side close", "/side sync", "/side clear"):
            self.main.side_command(command.split()[1])
        elif command == "/side":
            self.main.prompt.hide_side()
        elif command.startswith(("/", "!")):
            self.flash("Side accepts questions, /side sync, /side close and /side clear")
            self.prompt.buffer.insert_text(text)
        else:
            self.ask_side(text, source=self)

    def ask_side(self, text: str, *, source: Interactive) -> None:
        if self.busy:
            self.flash("Side is working. Send again when it finishes.")
            self.prompt.buffer.insert_text(source.expand_pastes(text))
            return
        question, images, labels, problems = source.compose(text)
        self.renderer.user(text, labels)
        for note in problems:
            self.renderer.notice(note, "warn")
        self.start_turn(question, images)

    def send(self, text: str, images: list[tuple[str, bytes]] | None = None) -> bool:
        try:
            parts = [image_part(data) for _, data in images or []]
            status, reply = self.agent.submit(text, [p for p in parts if p], clear_cancel=False)
        except Cancelled:
            self.renderer.interrupted()
            return False
        except Exception as exc:
            status, reply = "error", str(exc)
        self.wait_stage()
        self.renderer.settle()
        ok = status in ("done", "replied")
        self.renderer.close_turn(Text("✓ Side" if ok else reply, style="dim" if ok else "err"))
        return ok

    def dispose(self) -> None:
        with self.resources:
            self.status_cmd.close()
            self.interrupt()
            self.wait_stage(cut=True)
            if self.worker:
                self.worker.join()
            if hasattr(self.agent.provider, "close"):
                self.agent.provider.close()
