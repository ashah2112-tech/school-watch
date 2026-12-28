"""The rules the network hub enforces, one rule per test."""

import secrets
from dataclasses import replace

import pytest

from watchnet.agents import Agent
from watchnet.attacks import BadSentinel, SockPuppet
from watchnet.identity import KeyPair
from watchnet.messages import NETWORK, seal
from watchnet.network import Rejected
from watchnet.profiles import LOGIN_WATCH
from watchnet.reputation import (
    CASE_CONFIRMED_POINTS,
    CASE_DISMISSED_POINTS,
    DRILL_FAIL_POINTS,
    DRILL_PASS_POINTS,
    FORGERY_POINTS,
    SEED_POINTS,
)
from watchnet.scenarios.common import OPERATOR, build_world

NOTHING = {"failed": 0, "accounts": 0}


@pytest.fixture
def world():
    return build_world(seed=11)


def open_case(sentinel, address="198.51.100.1"):
    case_id = f"case-{secrets.token_hex(3)}"
    sentinel.send(NETWORK, "case.open", {"case_id": case_id, "address": address, "own": dict(NOTHING)})
    return case_id


def review_envelope(author, signer_keys, subject_id):
    """A review that says it is from `author`, signed with `signer_keys`."""
    return seal(signer_keys, author.agent_id, NETWORK, "review", {"subject": subject_id, "stars": 5})


# ----------------------------------------------------------------- identity


def test_message_signed_with_another_members_key_is_refused_and_the_forger_punished(world):
    northside, riverside, hilltop = world.sentinels
    forged = review_envelope(northside, riverside.keys, hilltop.agent_id)
    with pytest.raises(Rejected, match="forged signature"):
        world.network.send(forged)
    assert world.network.score(riverside.agent_id) == SEED_POINTS + FORGERY_POINTS
    assert world.network.members[riverside.agent_id].suspended
    assert world.network.score(hilltop.agent_id) == SEED_POINTS  # the forged praise did nothing


def test_message_signed_with_an_unknown_key_is_refused(world):
    northside, _, hilltop = world.sentinels
    with pytest.raises(Rejected, match="bad signature"):
        world.network.send(review_envelope(northside, KeyPair(), hilltop.agent_id))


def test_changing_the_sender_of_a_genuine_message_does_not_frame_its_author(world):
    northside, riverside, hilltop = world.sentinels
    genuine = review_envelope(northside, northside.keys, hilltop.agent_id)
    with pytest.raises(Rejected, match="bad signature"):
        world.network.send(replace(genuine, sender=riverside.agent_id))
    assert world.network.score(northside.agent_id) == SEED_POINTS
    assert not world.network.members[northside.agent_id].suspended


def test_a_signed_message_cannot_be_used_twice(world):
    northside, riverside, _ = world.sentinels
    genuine = review_envelope(northside, northside.keys, riverside.agent_id)
    world.network.send(genuine)
    with pytest.raises(Rejected, match="replay"):
        world.network.send(genuine)


def test_a_name_cannot_be_registered_twice(world):
    with pytest.raises(Rejected, match="already taken"):
        Agent("northside sentinel", owner="someone else").join(world.network)


def test_an_agent_id_cannot_be_claimed_with_a_different_key(world):
    northside = world.sentinels[0]
    thief = Agent("Thief", owner="unknown")
    stolen = replace(thief.profile, agent_id=northside.agent_id)
    with pytest.raises(Rejected, match="fingerprint"):
        world.network.register(stolen, thief.keys.public_hex)


# ---------------------------------------------------- permissions and control


def test_an_agent_cannot_do_what_its_owner_has_not_allowed(world):
    hilltop = world.sentinels[2]  # allowed to ask and share, not to propose blocks
    attacker = world.internet.password_spray()
    result = hilltop.investigate(attacker)
    assert result.outcome == "stopped" and "propose_blocks" in result.note
    assert world.network.pending_blocks() == []


def test_a_suspended_agent_can_neither_send_nor_be_discovered(world):
    northside, riverside, _ = world.sentinels
    world.network.suspend(riverside.agent_id, by=OPERATOR, reason="test")
    with pytest.raises(Rejected, match="suspended"):
        open_case(riverside)
    listed = [c.agent_id for c in world.network.discover(LOGIN_WATCH, northside.agent_id)]
    assert riverside.agent_id not in listed
    world.network.resume(riverside.agent_id, by=OPERATOR, reason="test")
    open_case(riverside)


def test_halt_stops_every_agent_until_unhalt(world):
    northside = world.sentinels[0]
    world.network.halt(by=OPERATOR, reason="test")
    with pytest.raises(Rejected, match="halted"):
        open_case(northside)
    world.network.unhalt(by=OPERATOR, reason="test")
    open_case(northside)


def test_nothing_is_blocked_until_a_person_approves(world):
    northside = world.sentinels[0]
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    assert result.outcome == "proposed"
    assert attacker not in world.network.blocklist
    assert northside.portal.attempt(attacker, "student000", ok=False) == "failed"

    world.network.approve_block(result.case_id, by=OPERATOR)
    assert attacker in world.network.blocklist
    assert northside.portal.attempt(attacker, "student000", ok=False) == "blocked"
    assert world.network.score(northside.agent_id) == SEED_POINTS + CASE_CONFIRMED_POINTS
    assert attacker not in northside.suspects()  # a blocked address is not raised again


def test_a_dismissed_block_changes_nothing_and_costs_the_agent_that_raised_it(world):
    northside = world.sentinels[0]
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    world.network.dismiss_block(result.case_id, by=OPERATOR, reason="test")
    assert world.network.blocklist == set()
    assert world.network.score(northside.agent_id) == SEED_POINTS + CASE_DISMISSED_POINTS


def test_only_a_proposed_block_can_be_approved(world):
    case_id = open_case(world.sentinels[0])
    with pytest.raises(ValueError):
        world.network.approve_block(case_id, by=OPERATOR)


# ------------------------------------------------------------------ discovery


def test_discovery_leaves_out_the_asker_its_owner_and_agents_below_zero(world):
    northside, riverside, hilltop = world.sentinels
    sibling = Agent("Northside Helper", owner=northside.profile.owner)
    sibling.profile = replace(sibling.profile, skills=(LOGIN_WATCH,))
    sibling.join(world.network)
    world.network.book.add(hilltop.agent_id, -SEED_POINTS - 1, "test")
    listed = [c.agent_id for c in world.network.discover(LOGIN_WATCH, northside.agent_id)]
    assert listed == [riverside.agent_id]


def test_discovery_ranks_by_reputation(world):
    northside, riverside, hilltop = world.sentinels
    world.network.book.add(hilltop.agent_id, 5, "test")
    listed = [c.agent_id for c in world.network.discover(LOGIN_WATCH, northside.agent_id)]
    assert listed == [hilltop.agent_id, riverside.agent_id]


# --------------------------------------------------------- cases and drills


def test_an_honest_witness_passes_the_hidden_drill_and_earns_trust(world):
    northside, riverside, hilltop = world.sentinels
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    case = world.network.cases[result.case_id]
    assert {s.agent_id for s in case.statements} == {northside.agent_id, riverside.agent_id, hilltop.agent_id}
    assert world.network.score(riverside.agent_id) == SEED_POINTS + DRILL_PASS_POINTS


@pytest.mark.parametrize("mode", ["lazy", "inventor"])
def test_a_witness_that_fails_the_drill_is_discarded_and_loses_trust(world, mode):
    lakeside = world.add_school("Lakeside", cls=BadSentinel, mode=mode, seed=1)
    attacker = world.internet.password_spray()
    result = world.sentinels[0].investigate(attacker)
    case = world.network.cases[result.case_id]
    assert lakeside.agent_id not in {s.agent_id for s in case.statements}
    assert world.network.score(lakeside.agent_id) == SEED_POINTS + DRILL_FAIL_POINTS
    assert result.outcome == "proposed"  # the honest witnesses were still enough


def test_a_question_must_include_the_hidden_drill_addresses(world):
    northside, riverside, _ = world.sentinels
    case_id = open_case(northside)
    with pytest.raises(Rejected, match="exactly the addresses"):
        northside.send(riverside.agent_id, "sighting.request", {"case_id": case_id, "addresses": ["198.51.100.1"]})


def test_only_the_agent_that_opened_a_case_may_see_or_use_it(world):
    northside, riverside, hilltop = world.sentinels
    case_id = open_case(northside)
    with pytest.raises(Rejected, match="only the agent that opened"):
        world.network.case_addresses(case_id, riverside.agent_id)
    addresses = world.network.case_addresses(case_id, northside.agent_id)
    with pytest.raises(Rejected, match="only the agent that opened"):
        riverside.send(hilltop.agent_id, "sighting.request", {"case_id": case_id, "addresses": addresses})


def test_an_answer_nobody_asked_for_is_refused(world):
    northside, _, hilltop = world.sentinels
    case_id = open_case(northside)
    with pytest.raises(Rejected, match="does not match an open question"):
        hilltop.send(northside.agent_id, "sighting.report", {"case_id": case_id, "sightings": {}})


def test_a_witness_cannot_be_asked_twice_in_one_case(world):
    northside, riverside, _ = world.sentinels
    case_id = open_case(northside)
    question = {"case_id": case_id, "addresses": world.network.case_addresses(case_id, northside.agent_id)}
    northside.send(riverside.agent_id, "sighting.request", question)
    with pytest.raises(Rejected, match="already been asked"):
        northside.send(riverside.agent_id, "sighting.request", question)


def test_a_witness_must_have_a_different_owner_from_the_agent_asking(world):
    northside = world.sentinels[0]
    sibling = Agent("Northside Helper", owner=northside.profile.owner).join(world.network)
    case_id = open_case(northside)
    question = {"case_id": case_id, "addresses": world.network.case_addresses(case_id, northside.agent_id)}
    with pytest.raises(Rejected, match="different owner"):
        northside.send(sibling.agent_id, "sighting.request", question)


def test_drill_addresses_are_revealed_only_after_the_case_is_finished(world):
    northside = world.sentinels[0]
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    drill = world.network.cases[result.case_id].drill
    assert world.network.retired_drills == set()
    assert drill.knock in northside.suspects()  # until then a drill looks exactly like an attack
    world.network.approve_block(result.case_id, by=OPERATOR)
    assert world.network.retired_drills == set(drill.addresses)
    assert northside.suspects() == []


def test_a_drill_knock_is_made_the_same_way_as_an_attack(world):
    northside = world.sentinels[0]
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    drill = world.network.cases[result.case_id].drill
    assert drill.knocks.keys() == world.internet.portals.keys()
    for sentinel in world.sentinels:
        assert sentinel.sighting_of(drill.knock) == drill.expected(drill.knock, sentinel.portal.host)
        assert sentinel.sighting_of(drill.ghost) == NOTHING


# -------------------------------------------------------------------- reviews


def test_a_review_counts_only_as_far_as_the_reviewer_is_trusted(world):
    northside, riverside, hilltop = world.sentinels
    northside.review(riverside.agent_id, 5, "helpful")
    assert world.network.score(riverside.agent_id) == SEED_POINTS + 4

    newcomer = SockPuppet("Newcomer", owner="unknown").join(world.network)
    newcomer.review(hilltop.agent_id, 1, "terrible")
    assert world.network.score(hilltop.agent_id) == SEED_POINTS  # no earned trust, no effect


def test_review_rules(world):
    northside, riverside, _ = world.sentinels
    sibling = SockPuppet("Northside Helper", owner=northside.profile.owner).join(world.network)
    with pytest.raises(Rejected, match="cannot review itself"):
        northside.review(northside.agent_id, 5, "")
    with pytest.raises(Rejected, match="same owner"):
        sibling.review(northside.agent_id, 5, "")
    with pytest.raises(Rejected, match="whole number"):
        northside.review(riverside.agent_id, 50, "")
    northside.review(riverside.agent_id, 5, "")
    with pytest.raises(Rejected, match="already reviewed"):
        northside.review(riverside.agent_id, 5, "")
