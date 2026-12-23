"""CLI token accounting from local journals. No model calls or prompt content are needed."""
from __future__ import annotations

import json
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from threading import Lock
from typing import Any, Iterator

from rich.console import Group
from rich.table import Table
from rich.text import Text


@dataclass
class Tokens:
    requests: int = 0
    inputs: int = 0
    cached: int = 0
    output: int = 0
    reasoning: int = 0

    @property
    def uncached(self) -> int:
        return self.inputs - self.cached

    @property
    def hit(self) -> str:
        return f"{self.cached / self.inputs:.0%}" if self.inputs else "—"

    @property
    def warning(self) -> bool:
        return self.uncached >= 50_000 and self.cached * 2 < self.inputs

    def add(self, event: dict[str, Any], new: bool = True) -> None:
        self.requests += int(new)
        self.inputs += event.get("input_tokens") or 0
        self.cached += event.get("cached_tokens") or 0
        self.output += event.get("output_tokens") or 0
        self.reasoning += event.get("reasoning_tokens") or 0


def events(path: Path, offset: int = 0) -> Iterator[tuple[int, dict[str, Any]]]:
    # A journal may disappear while another terminal clears its Side. Never interrupt a running turn.
    with suppress(OSError), path.open("rb") as stream:
        stream.seek(offset)
        for line in stream:
            if not line.endswith(b"\n"):  # A concurrent writer may still be appending this record.
                break
            offset += len(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and isinstance(event.get("ts"), (float, int)):
                yield offset, event


def request_id(event: dict[str, Any]) -> tuple[int, int] | None:
    # WebSocket continuations share a request number, but each response reports its own usage.
    if event.get("request") is not None:
        return event.get("turn", 0), event["request"]
    return None


def measured(event: dict[str, Any]) -> bool:
    return event.get("kind") == "model_call" or (event.get("kind") == "cache_keepalive" and event.get("ok"))


class Monitor:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "log" / "journal.jsonl"
        self.lock = Lock()
        self.offset = 0
        self.turn = Tokens()
        self.total = Tokens()
        self.previous: tuple[int, int] | None = None
        self.recent: deque[tuple[float, Tokens]] = deque(maxlen=8)
        self.refresh()

    def refresh(self) -> None:
        with self.lock:
            for self.offset, event in events(self.path, self.offset):
                if event.get("kind") == "user" and not event.get("queued") and not event.get("context_only"):
                    self.turn = Tokens()
                    self.previous = None
                if not measured(event):
                    continue
                key = request_id(event)
                new = key is None or key != self.previous
                if new:
                    self.recent.append((event["ts"], Tokens()))
                self.previous = key
                self.turn.add(event, new)
                self.total.add(event, new)
                self.recent[-1][1].add(event, new)

    def details(self, label: str) -> Group:
        self.refresh()
        with self.lock:
            grid = summary(label, ("Last turn", self.turn), ("Session", self.total))
            recent = Table.grid(padding=(0, 1))
            titles = ("Recent", "Input", "Cached", "Output", "Hit")
            for title in titles:
                recent.add_column(justify="left" if title == "Recent" else "right")
            if self.recent:
                recent.add_row(*titles, style="bold")
            for ts, tokens in self.recent:
                recent.add_row(datetime.fromtimestamp(ts).strftime("%H:%M:%S"), f"{tokens.inputs:,}",
                               f"{tokens.cached:,}", f"{tokens.output:,}",
                               Text(tokens.hit, style="warn" if tokens.warning else ""))
            return Group(grid, Text(), recent)


def summary(label: str, *columns: tuple[str, Tokens]) -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column()
    for _ in columns:
        table.add_column(justify="right")
    table.add_row(Text(label, style="bold"), *(Text(name, style="bold") for name, _ in columns))
    for title, attr in (("Requests", "requests"), ("Input", "inputs"), ("Cached", "cached"),
                        ("Uncached", "uncached"), ("Output", "output"), ("└ Reasoning", "reasoning")):
        table.add_row(title, *(f"{getattr(tokens, attr):,}" for _, tokens in columns))
    table.add_row("Cache hit", *(tokens.hit for _, tokens in columns))
    return table


def today(root: Path) -> Table:
    day = date.today()
    main, side, total = Tokens(), Tokens(), Tokens()
    seen: dict[str, Path] = {}
    for folder in root.iterdir() if root.is_dir() else ():
        for base, group in ((folder, main), (folder / ".state" / "side", side)):
            path = base / "log" / "journal.jsonl"
            if not path.is_file() or datetime.fromtimestamp(path.stat().st_mtime).date() < day:
                continue
            previous = None
            for _, event in events(path):
                if not measured(event) or datetime.fromtimestamp(event["ts"]).date() != day:
                    continue
                # /fork copies the parent's journal verbatim. Count each original usage record once.
                record = json.dumps(event, sort_keys=True)
                if seen.setdefault(record, base) != base:
                    continue
                key = request_id(event)
                new = key is None or key != previous
                group.add(event, new)
                total.add(event, new)
                previous = key
    return summary(day.isoformat(), ("Main", main), ("Side", side), ("Total", total))
