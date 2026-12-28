"""Scenario: three sentinels catch an attack that none of them can see alone."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from ..console import Console
from ..evidence import ALARM_LINE
from ..readers import RuleReader
from ..reporting import heading, print_profiles, print_scores, print_timeline, save_run, score_changes, snapshot
from .common import OPERATOR, ReaderChoice, build_world


def run(seed: int | None, out: Path, person: Callable[[str], str] | None = None,
        readers: ReaderChoice = RuleReader) -> int:
    """Run the demo. With `person` (a way to read a line from the keyboard), a real person is in control."""
    world = build_world(seed, readers)
    network = world.network
    northside = world.sentinels[0]
    attacker = world.internet.password_spray()

    heading("Agent profiles")
    print_profiles(network)

    heading("What each school sees on its own")
    alone = {}
    for sentinel in world.sentinels:
        seen = sentinel.sighting_of(attacker)
        alone[sentinel.name] = seen["failed"]
        print(f"  {sentinel.name}: {seen['failed']} failed logins from {attacker}. "
              f"That is below the alarm line of {ALARM_LINE}, so no alarm.")

    before = snapshot(network, world.sentinels)
    console = None
    if person is not None:
        heading("You are the person in control")
        print("  Each message an agent sends is shown as it happens, and the agents wait for you.")
        console = Console(network, ask=person)
    suspects = northside.suspects()  # Northside picks what to investigate from its own log
    result = northside.investigate(suspects[0]) if suspects else None
    proposed = result is not None and result.outcome == "proposed"
    decision = "nothing was proposed"
    if proposed and console:
        decision = console.decide_block(result.case_id)
    elif proposed:
        # No person at the keyboard: the script stands in for one and approves.
        network.approve_block(result.case_id, by=OPERATOR)
        decision = "approved"

    heading("What each agent did, and why")
    print_timeline(network)

    heading("Reputation, before -> after the case")
    scores = score_changes(network, before)
    print_scores(scores)

    heading("Result")
    print(f"  {result.note if result else 'Northside found nothing suspicious in its own log'}")
    retries = {s.profile.owner: s.portal.attempt(attacker, "student000", ok=False) for s in world.sentinels}
    for name, outcome in retries.items():
        print(f"  The attacker tries again at {name}: {outcome}")

    print(f"  The person's decision: {decision}")

    blocked_everywhere = set(retries.values()) == {"blocked"}
    caught = proposed and result.address == attacker and blocked_everywhere
    # With a person in control, the run went as intended if the block follows their decision.
    as_intended = caught if console is None else blocked_everywhere == (decision == "approved")
    summary = {
        "attacker": attacker,
        "failed_logins_each_school_saw_alone": alone,
        "alarm_line": ALARM_LINE,
        "note": result.note if result else "",
        "person_decision": decision,
        "attacker_blocked_everywhere": caught,
        "scores": scores,
    }
    save_run(out / "demo", network, summary)
    return 0 if as_intended else 1
