"""A person at the keyboard: watch each agent message as it happens, stop agents and decide blocks.

The console listens to the audit log. After every message an agent sends, it
shows the message and waits. The person can let it continue, stop one agent or
halt every agent. When agents propose a block, the person approves or dismisses it.
"""

from __future__ import annotations

from typing import Callable

from .audit import Entry
from .evidence import weigh
from .network import Network

PERSON = "person at the keyboard"
STEP_PROMPT = "    [Enter] continue   s = stop one agent   h = halt every agent   g = go on without pausing > "
BLOCK_PROMPT = "    a = approve the block   d = dismiss it > "


class Console:
    def __init__(self, network: Network, ask: Callable[[str], str] = input, say: Callable[[str], None] = print) -> None:
        self.network = network
        self.ask = ask  # how to read one line from the person
        self.say = say
        self.pausing = True
        self.nobody_there = False  # set when the keyboard is closed, so nothing waits forever
        network.audit.subscribe(self._on_entry)

    def _on_entry(self, entry: Entry) -> None:
        """Called for every new log entry. Pause after each message an agent sends."""
        if self.pausing and entry.envelope is not None:
            self.say("  " + entry.describe())
            self._pause()

    def _answer(self, prompt: str) -> str:
        try:
            return self.ask(prompt).strip().lower()
        except EOFError:
            self.nobody_there = True
            self.pausing = False
            return ""

    def _pause(self) -> None:
        while not self.nobody_there:
            answer = self._answer(STEP_PROMPT)
            if answer == "":
                return
            if answer == "g":
                self.pausing = False
                return
            if answer == "h":
                self.network.halt(by=PERSON, reason="halted from the keyboard")
                self.say("    every agent is halted: no further message will be accepted")
                return
            if answer == "s" and self._stop_one():
                return

    def _stop_one(self) -> bool:
        """Ask which agent to stop. Return True if one was stopped."""
        running = [member.profile for member in self.network.members.values() if not member.suspended]
        for number, profile in enumerate(running, start=1):
            self.say(f"      {number}. {profile.name}")
        choice = self._answer("    which agent? (number) > ")
        if not choice.isdigit() or not 1 <= int(choice) <= len(running):
            self.say("    no agent stopped")
            return False
        chosen = running[int(choice) - 1]
        self.network.suspend(chosen.agent_id, by=PERSON, reason="stopped from the keyboard")
        self.say(f"    {chosen.name} is stopped: it can no longer send, receive or be discovered")
        return True

    def decide_block(self, case_id: str) -> str:
        """Ask the person about a proposed block. Return "approved", "dismissed" or "left waiting"."""
        case = self.network.cases[case_id]
        self.say(f"\n  The agents propose blocking {case.address} at every school.")
        self.say(f"  Evidence: {weigh(case.statements).reason}")
        while not self.nobody_there:
            answer = self._answer(BLOCK_PROMPT)
            if answer == "a":
                self.network.approve_block(case_id, by=PERSON)
                return "approved"
            if answer == "d":
                self.network.dismiss_block(case_id, by=PERSON, reason="dismissed from the keyboard")
                return "dismissed"
        return "left waiting"  # nobody answered, so nothing is blocked
