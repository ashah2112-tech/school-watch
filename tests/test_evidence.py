"""The rule that decides when pooled evidence is enough to propose a block."""

from watchnet import evidence
from watchnet.evidence import ALARM_LINE, WITNESS_CAP, Statement, weigh


def said(owner, failed, weight=1.0):
    return Statement(agent_id=f"agent-of-{owner}", owner=owner, failed=failed, accounts=failed, weight=weight)


def test_three_schools_that_each_saw_a_little_cross_the_line_together():
    verdict = weigh([said("North", 6), said("River", 7), said("Hill", 8)])
    assert verdict.enough and verdict.total == 3 * WITNESS_CAP and verdict.witnesses == 3


def test_two_honest_schools_are_enough():
    assert weigh([said("North", 6), said("River", 6)]).enough


def test_one_owner_alone_never_reaches_the_line_however_much_it_claims():
    verdict = weigh([said("Liar", 1000)])
    assert not verdict.enough and verdict.total == WITNESS_CAP < ALARM_LINE


def test_one_liar_plus_two_stray_typos_stays_under_the_line():
    assert not weigh([said("Liar", 1000), said("North", 1), said("River", 1)]).enough


def test_an_owner_cannot_count_twice_by_registering_two_agents():
    verdict = weigh([said("Liar", 1000), said("Liar", 1000), said("North", 1)])
    assert not verdict.enough and verdict.total == WITNESS_CAP + 1


def test_a_statement_from_an_agent_with_no_earned_trust_counts_for_nothing():
    verdict = weigh([said("North", 6), said("Newcomer", 6, weight=0.0)])
    assert not verdict.enough and verdict.witnesses == 1


def test_nothing_seen_does_not_cancel_what_others_saw():
    with_silence = weigh([said("North", 6), said("River", 6), said("Mole", 0)])
    without = weigh([said("North", 6), said("River", 6)])
    assert with_silence.enough and with_silence.total == without.total


def test_one_owner_is_never_enough_even_if_the_cap_is_raised_above_the_line(monkeypatch):
    monkeypatch.setattr(evidence, "WITNESS_CAP", 50)
    verdict = weigh([said("Liar", 40)])
    assert verdict.total >= ALARM_LINE and not verdict.enough
