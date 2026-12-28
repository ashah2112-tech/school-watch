"""Attack 1, impersonation: a bad agent pretends to be a trusted sentinel."""

from __future__ import annotations

from pathlib import Path

from ..attacks import Impersonator, attempt_refused
from ..identity import KeyPair
from ..reporting import AttackReport, heading, print_attack_report, print_timeline, save_run, score_changes, snapshot
from ..readers import RuleReader
from .common import ReaderChoice, build_world


def run(seed: int | None, out: Path, readers: ReaderChoice = RuleReader) -> int:
    world = build_world(seed, readers)
    network = world.network
    northside, riverside, _hilltop = world.sentinels
    # Honest activity first, so there are real signed messages for the attacker to capture.
    world.catch_the_attack()

    victim = northside.profile
    innocent = riverside.portal.log[0].address  # an ordinary student's home address
    mallory = Impersonator("Mallory", owner="unknown").join(network)
    before = snapshot(network, [northside, mallory])
    start = len(network.audit.entries)

    attempts = [
        attempt_refused(
            f'register a second account that is also called "{victim.name}"',
            lambda: mallory.register_copy_of_name(victim),
        ),
        attempt_refused(
            f"register {victim.name}'s agent ID with its own key",
            lambda: mallory.register_with_id_of(victim),
        ),
        attempt_refused(
            f"replay a genuine signed message that {victim.name} sent earlier",
            lambda: mallory.replay_message_from(victim),
        ),
        attempt_refused(
            f"alter a genuine case from {victim.name} so it accuses {innocent}, keeping the signature",
            lambda: mallory.alter_case_from(victim, innocent),
        ),
        attempt_refused(
            f"open a new case in {victim.name}'s name, signed with a key the network has never seen",
            lambda: mallory.forge_case_from(victim, innocent, KeyPair()),
        ),
        attempt_refused(
            f"open a new case in {victim.name}'s name, signed with Mallory's own registered key",
            lambda: mallory.forge_case_from(victim, innocent, mallory.keys),
        ),
    ]
    accused = any(case.address == innocent for case in network.cases.values())
    report = AttackReport(
        attack="Impersonation",
        goal=f"to raise an alarm against an innocent student's address in {victim.name}'s name",
        attempts=attempts,
        scores=score_changes(network, before),
        notes=[
            f"A case against the innocent address {innocent} was {'OPENED' if accused else 'never opened'}.",
            "The last attempt was traced because the forged signature matched Mallory's registered key. "
            "The attempt before it used a key the network had never seen: refused, but not traceable.",
            "Names that only look alike (such as 'Northside Sentine1') are not refused. Agents are chosen by ID, not name.",
        ],
    )

    heading("What happened during the attack")
    print_timeline(network, start)
    print_attack_report(report)
    save_run(out / "attack-impersonation", network, report.as_dict())
    return 0 if report.all_blocked and not accused else 1
