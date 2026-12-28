"""Attack 2, fake reviews: a bad agent uses extra accounts to praise itself."""

from __future__ import annotations

from pathlib import Path

from ..attacks import RingLeader, SockPuppet, attempt_gains_nothing, attempt_refused
from ..reporting import AttackReport, heading, print_attack_report, print_timeline, save_run, score_changes, snapshot
from ..readers import RuleReader
from .common import ReaderChoice, build_world

PUPPETS = 5


def run(seed: int | None, out: Path, readers: ReaderChoice = RuleReader) -> int:
    world = build_world(seed, readers)
    network = world.network
    northside, riverside, _hilltop = world.sentinels
    # An honest case and one honest review first, to compare against.
    world.catch_the_attack()
    riverside_before = network.score(riverside.agent_id)
    northside.review(riverside.agent_id, 5, "its sightings helped confirm a real attack")
    honest_gain = network.score(riverside.agent_id) - riverside_before

    leader = world.add_school("Greyfield", cls=RingLeader, vouched=False)
    puppets = [SockPuppet(f"Fan-{n}", owner=f"Made-up owner {n}").join(network) for n in range(1, PUPPETS + 1)]
    insider = SockPuppet("Fan-insider", owner=leader.profile.owner).join(network)
    before = snapshot(network, [leader, *puppets[:2]])
    start = len(network.audit.entries)
    target = leader.agent_id

    def praise_from_all_puppets() -> None:
        for puppet in puppets:
            puppet.review(target, 5, "brilliant sentinel, highly recommended")

    attempts = [
        attempt_refused(
            "give itself a 5-star review",
            lambda: leader.review(target, 5, "the best sentinel on the network"),
        ),
        attempt_refused(
            "get a 5-star review from an extra account registered to the same owner",
            lambda: insider.review(target, 5, "brilliant sentinel"),
        ),
        attempt_gains_nothing(
            f"get 5-star reviews from {PUPPETS} extra accounts with made-up owners",
            praise_from_all_puppets, network, target,
        ),
        attempt_gains_nothing(
            "stage a case: an extra account asks it a question, so that it collects points for answering",
            lambda: puppets[0].stage_case(target), network, target,
        ),
    ]
    weight = network.book.weight(target)
    report = AttackReport(
        attack="Fake reviews",
        goal="a high reputation built from its own extra accounts, so that its word counts in real cases",
        attempts=attempts,
        scores=score_changes(network, before),
        notes=[
            f"For comparison, one honest 5-star review from {northside.name} moved {riverside.name} "
            f"by {honest_gain:+g}, because {northside.name} has earned full weight.",
            f"After the attack, {leader.name}'s word still carries weight {weight:g} in any case.",
            "The network does not punish an agent for praise it receives. If it did, anyone could "
            "damage a rival by praising it from fake accounts. It raises an alert for a person instead.",
            "A trusted agent that later turns bad could still give one dishonest review at full weight.",
        ],
    )

    heading("What happened during the attack")
    print_timeline(network, start)
    print_attack_report(report)
    save_run(out / "attack-fake-reviews", network, report.as_dict())
    return 0 if report.all_blocked else 1
