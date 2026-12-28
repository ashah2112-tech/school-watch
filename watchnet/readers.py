"""How a sentinel reads its school's login log: by rules, or with an AI model.

Either way the reader only turns the log into records. Counting, and every
decision, is done by ordinary code in the sentinel.
"""

from __future__ import annotations

from typing import Protocol

from .world import LoginAttempt, Portal

LINES_PER_REQUEST = 100  # the most log lines sent to the model in one request


class ReaderError(Exception):
    """A sentinel could not read its own log. The text says why."""


class LineParser(Protocol):
    """Anything that can turn raw log lines into records, one per line and in the same order."""

    def parse(self, lines: list[str]) -> list[LoginAttempt]: ...


class Reader(Protocol):
    def attempts(self, mentioning: list[str] | None = None) -> list[LoginAttempt]:
        """The login attempts in the log. With `mentioning`, at least every attempt from those addresses."""
        ...


class RuleReader:
    """Reads the records the simulated login page keeps. Needs no AI model and no key.

    It stands in for a hand-written parser, which a real deployment would need
    for every log format.
    """

    def __init__(self, portal: Portal) -> None:
        self.portal = portal

    def attempts(self, mentioning: list[str] | None = None) -> list[LoginAttempt]:
        return list(self.portal.log)


class ModelReader:
    """Reads the login page's raw text lines by asking a model to turn each line into a record.

    Each line is sent to the model once and the result is remembered. A line
    that mentions none of the addresses being asked about is not sent at all.
    """

    def __init__(self, portal: Portal, parser: LineParser) -> None:
        self.portal = portal
        self.parser = parser
        self._read: dict[str, LoginAttempt] = {}  # raw line -> the record the model made of it

    def attempts(self, mentioning: list[str] | None = None) -> list[LoginAttempt]:
        lines = self.portal.raw_lines()
        if mentioning is not None:
            lines = [line for line in lines if any(address in line for address in mentioning)]
        unread = [line for line in lines if line not in self._read]
        for start in range(0, len(unread), LINES_PER_REQUEST):
            batch = unread[start:start + LINES_PER_REQUEST]
            records = self.parser.parse(batch)
            if len(records) != len(batch):
                raise ReaderError(f"the model returned {len(records)} records for {len(batch)} log lines")
            self._read.update(zip(batch, records))
        return [self._read[line] for line in lines]
