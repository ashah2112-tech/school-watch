"""The audit log: a record of what every agent did and why, for people to read."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

# Outcomes an entry can have.
OK = "ok"
REJECTED = "rejected"
SCORE = "score"  # a reputation change
CONTROL = "control"  # vouching for, stopping or resuming an agent
ALERT = "alert"  # something a person should look at


@dataclass(frozen=True)
class Entry:
    seq: int
    at: float
    actor: str
    action: str
    outcome: str
    target: str = ""
    detail: str = ""
    envelope: dict | None = None  # the signed message, when the entry is one

    def describe(self) -> str:
        who = f"{self.actor} -> {self.target}" if self.target else self.actor
        return f"{self.seq:>3}  {who:<42} {self.action:<17} {self.outcome:<9} {self.detail}"


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self._listeners: list[Callable[[Entry], None]] = []

    def subscribe(self, listener: Callable[[Entry], None]) -> None:
        """Call `listener` with every new entry, as it is recorded."""
        self._listeners.append(listener)

    def record(
        self,
        actor: str,
        action: str,
        outcome: str,
        target: str = "",
        detail: str = "",
        envelope: dict | None = None,
    ) -> Entry:
        entry = Entry(len(self.entries) + 1, time.time(), actor, action, outcome, target, detail, envelope)
        self.entries.append(entry)
        for listener in self._listeners:
            listener(entry)
        return entry

    def last(self, action: str, actor: str | None = None) -> Entry | None:
        """The most recent entry with this action (and actor, if given)."""
        for entry in reversed(self.entries):
            if entry.action == action and actor in (None, entry.actor):
                return entry
        return None

    def save(self, path: Path) -> None:
        """Write the log as JSON Lines, one entry per line."""
        with path.open("w", encoding="utf-8") as file:
            for entry in self.entries:
                file.write(json.dumps(asdict(entry)) + "\n")
