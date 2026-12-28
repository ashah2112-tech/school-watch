"""Scenario: three sentinels catch an attack that none of them can see alone."""

from __future__ import annotations

from pathlib import Path

from ..evidence import ALARM_LINE
from ..reporting import heading, print_profiles, print_scores, print_timeline, save_run, score_changes, snapshot
from .common import OPERATOR, build_world


def run(seed: int | None, out: Path) -> int:
    world = build_world(seed)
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
    suspects = northside.suspects()  # Northside picks what to investigate from its own log
    result = northside.investigate(suspects[0]) if suspects else None
    proposed = result is not None and result.outcome == "proposed"
    if proposed:
        # Stand-in for a person reading the proposal and pressing "approve".
        network.approve_block(result.case_id, by=OPERATOR)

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

    caught = proposed and result.address == attacker and set(retries.values()) == {"blocked"}
    summary = {
        "attacker": attacker,
        "failed_logins_each_school_saw_alone": alone,
        "alarm_line": ALARM_LINE,
        "note": result.note if result else "",
        "attacker_blocked_everywhere": caught,
        "scores": scores,
    }
    save_run(out / "demo", network, summary)
    return 0 if caught else 1
