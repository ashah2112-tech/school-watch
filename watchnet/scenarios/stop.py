"""Scenario: a person stops one agent mid-case, then stops the whole network."""

from __future__ import annotations

from pathlib import Path

from ..audit import OK, Entry
from ..reporting import heading, print_timeline, save_run
from ..readers import RuleReader
from .common import ReaderChoice, OPERATOR, build_world


def run(seed: int | None, out: Path, readers: ReaderChoice = RuleReader) -> int:
    world = build_world(seed, readers)
    network = world.network
    northside, riverside, _hilltop = world.sentinels
    attacker = world.internet.password_spray()
    start = len(network.audit.entries)
    pressed = False

    def press_stop(entry: Entry) -> None:
        """Stand in for a person watching the log: stop Riverside's sentinel the moment it is asked."""
        nonlocal pressed
        if entry.action == "sighting.request" and entry.outcome == OK and entry.target == riverside.name and not pressed:
            pressed = True
            network.suspend(riverside.agent_id, by=OPERATOR, reason="stop pressed while it was answering")

    network.audit.subscribe(press_stop)
    first = northside.investigate(attacker)
    riverside_counted = any(s.agent_id == riverside.agent_id for s in network.cases[first.case_id].statements)

    network.halt(by=OPERATOR, reason="stop every agent while a person reads the log")
    while_halted = northside.investigate(attacker)
    network.unhalt(by=OPERATOR, reason="finished reading the log")
    network.resume(riverside.agent_id, by=OPERATOR, reason="nothing wrong found; allowed to continue")
    pending = [case.case_id for case in network.pending_blocks()]

    heading("What happened")
    print_timeline(network, start)
    heading("Result")
    print(f"  Riverside's sentinel stopped mid-answer: its answer was {'COUNTED' if riverside_counted else 'not counted'}")
    print(f"  The case carried on without it: {first.note}")
    print(f"  With the whole network halted: {while_halted.note}")
    print(f"  Blocks still waiting for a person: {len(pending)}")

    worked = not riverside_counted and while_halted.outcome == "stopped"
    summary = {
        "stopped_agent_was_counted": riverside_counted,
        "case_without_it": first.note,
        "while_halted": while_halted.note,
        "blocks_waiting_for_a_person": pending,
        "stop_worked": worked,
    }
    save_run(out / "stop", network, summary)
    return 0 if worked else 1
