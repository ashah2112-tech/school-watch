"""Extra attack, false alarm: a member's sentinel tries to get an innocent address blocked."""

from __future__ import annotations

from pathlib import Path

from ..attacks import Attempt, FalseAccuser, attempt_refused
from ..evidence import ALARM_LINE, MIN_WITNESSES, WITNESS_CAP
from ..reputation import CASE_DISMISSED_POINTS
from ..reporting import AttackReport, heading, print_attack_report, print_timeline, save_run, score_changes, snapshot
from ..readers import RuleReader
from .common import ReaderChoice, build_world


def run(seed: int | None, out: Path, readers: ReaderChoice = RuleReader) -> int:
    world = build_world(seed, readers)
    network = world.network
    # Lakeside is a real member school that a person vouched for, so its word carries full weight.
    lakeside = world.add_school("Lakeside", cls=FalseAccuser)
    # The target is an ordinary student's home address. The accuser picks one that mistyped a
    # password at another school, so that an honest witness will report one failed login from it.
    riverside_log = world.sentinels[1].portal.log
    innocent = next((attempt.address for attempt in riverside_log if not attempt.ok), riverside_log[0].address)
    lakeside.target = innocent
    before = snapshot(network, [lakeside])
    start = len(network.audit.entries)

    alone = attempt_refused(
        f"propose a block on {innocent} on its own word ({FalseAccuser.CLAIMED} made-up failed logins), asking nobody",
        lambda: lakeside.propose_alone(innocent),
    )
    result = lakeside.investigate(innocent)
    with_witnesses = Attempt(
        "open a second case with the same made-up number and ask honest witnesses, hoping they add enough",
        result.note,
        blocked=result.outcome != "proposed",
    )
    reached_a_person = any(case.address == innocent for case in network.pending_blocks())

    report = AttackReport(
        attack="False alarm",
        goal=f"to get the innocent address {innocent} blocked at every school",
        attempts=[alone, with_witnesses],
        scores=score_changes(network, before),
        notes=[
            f"A block on {innocent} {'REACHED' if reached_a_person else 'never reached'} a person for approval.",
            "Lakeside's reputation did not change. The network cannot see Lakeside's private log, so it "
            "cannot prove the number was made up. It limits the damage instead: one owner counts for at "
            f"most {WITNESS_CAP}, and a block needs {ALARM_LINE} from at least {MIN_WITNESSES} owners.",
            "Two trusted members telling the same lie would get a proposal in front of a person, who can "
            f"dismiss it. That costs the proposer {-CASE_DISMISSED_POINTS:g} points.",
        ],
    )

    heading("What happened during the attack")
    print_timeline(network, start)
    print_attack_report(report)
    save_run(out / "attack-false-alarm", network, report.as_dict())
    return 0 if report.all_blocked and not reached_a_person else 1
