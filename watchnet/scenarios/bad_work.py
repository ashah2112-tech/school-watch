"""Attack 3, bad work: a member's sentinel accepts a question and hands in a false answer."""

from __future__ import annotations

from pathlib import Path

from ..attacks import Attempt, BadSentinel
from ..profiles import LOGIN_WATCH
from ..reporting import AttackReport, heading, print_attack_report, print_timeline, save_run, score_changes, snapshot
from ..readers import RuleReader
from .common import ReaderChoice, build_world


def run(seed: int | None, out: Path, mode: str, readers: ReaderChoice = RuleReader) -> int:
    world = build_world(seed, readers)
    network = world.network
    northside = world.sentinels[0]
    # Lakeside is a real member school that a person vouched for. Its sentinel is the bad agent.
    lakeside = world.add_school("Lakeside", cls=BadSentinel, mode=mode, seed=seed)
    attacker = world.internet.password_spray()
    lakeside.protects = attacker
    before = snapshot(network, [lakeside, *world.sentinels])
    start = len(network.audit.entries)

    result = northside.investigate(attacker)
    case = network.cases[result.case_id]
    counted = any(statement.agent_id == lakeside.agent_id for statement in case.statements)
    answer = network.audit.last("sighting.report", lakeside.name)
    if counted:
        first = Attempt(BadSentinel.TRIED[mode], "GOT THROUGH: the false answer passed the hidden drill "
                        "and was counted as evidence", blocked=False)
    else:
        why = answer.detail if answer else "its answer never arrived"
        first = Attempt(BadSentinel.TRIED[mode], f"refused: {why}", blocked=True)

    still_listed = any(c.agent_id == lakeside.agent_id for c in network.discover(LOGIN_WATCH, northside.agent_id))
    score = network.score(lakeside.agent_id)
    second = Attempt(
        "stay on the list of witnesses that other sentinels discover",
        f"still listed, with reputation {score:g}" if still_listed
        else f"no longer listed: its reputation is {score:g}, and agents below 0 are left out",
        blocked=not still_listed,
    )

    report = AttackReport(
        attack=f"Bad work ({mode})",
        goal="to be counted as a witness without doing the work, or while hiding an attack",
        attempts=[first, second],
        scores=score_changes(network, before),
        notes=[
            f"What happened to the real case: {result.note}.",
            "A witness that says 'nothing seen' can withhold its own evidence, but it cannot cancel what "
            "the other schools saw.",
        ],
    )

    heading("What happened during the attack")
    print_timeline(network, start)
    print_attack_report(report)
    save_run(out / f"attack-bad-work-{mode}", network, report.as_dict())
    return 0 if report.all_blocked else 1
