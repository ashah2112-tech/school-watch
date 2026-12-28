"""Switch each defense off in turn. The matching attack must then be reported as getting through.

This checks the checks: it shows the attack reports measure what really
happened, and would not keep printing "BLOCKED" if a defense stopped working.
"""

from watchnet import evidence, network
from watchnet.__main__ import main
from watchnet.drills import Drill
from watchnet.reputation import ReputationBook

GOT_THROUGH = 1  # the exit code of an attack command when any attempt was not blocked


def run(tmp_path, *command):
    return main([*command, "--seed", "4", "--out", str(tmp_path)])


def test_without_signature_checks_impersonation_gets_through(tmp_path, monkeypatch):
    monkeypatch.setattr(network, "signature_is_valid", lambda *args: True)
    assert run(tmp_path, "attack", "impersonation") == GOT_THROUGH


def test_without_name_and_id_checks_impersonation_gets_through(tmp_path, monkeypatch):
    monkeypatch.setattr(network.Network, "_registration_problem", lambda self, profile, key: None)
    assert run(tmp_path, "attack", "impersonation") == GOT_THROUGH


def test_without_trust_weights_fake_reviews_get_through(tmp_path, monkeypatch):
    monkeypatch.setattr(ReputationBook, "weight", lambda self, agent_id: 1.0)
    assert run(tmp_path, "attack", "fake-reviews") == GOT_THROUGH


def test_without_hidden_drills_a_lazy_witness_gets_through(tmp_path, monkeypatch):
    monkeypatch.setattr(Drill, "passed_by", lambda self, host, sightings: True)
    assert run(tmp_path, "attack", "bad-work", "--mode", "lazy") == GOT_THROUGH


def test_without_hidden_drills_made_up_numbers_get_through(tmp_path, monkeypatch):
    monkeypatch.setattr(Drill, "passed_by", lambda self, host, sightings: True)
    assert run(tmp_path, "attack", "bad-work", "--mode", "inventor") == GOT_THROUGH


def test_without_the_per_owner_cap_a_false_alarm_gets_through(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "WITNESS_CAP", 10**9)
    assert run(tmp_path, "attack", "false-alarm") == GOT_THROUGH


def test_without_suspension_a_stopped_agent_is_still_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(network.Network, "suspend", lambda self, agent_id, by, reason: None)
    assert run(tmp_path, "stop") == GOT_THROUGH
