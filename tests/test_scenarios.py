"""Run every scenario end to end, the same way the command line does."""

import json

import pytest

from watchnet.__main__ import main


def summary(folder):
    return json.loads((folder / "summary.json").read_text())


@pytest.mark.parametrize("seed", range(1, 21))
def test_demo_catches_an_attack_no_school_could_see_alone(tmp_path, seed):
    assert main(["demo", "--seed", str(seed), "--out", str(tmp_path)]) == 0
    result = summary(tmp_path / "demo")
    assert result["attacker_blocked_everywhere"]
    assert all(seen < result["alarm_line"] for seen in result["failed_logins_each_school_saw_alone"].values())


@pytest.mark.parametrize("seed", range(1, 6))
def test_stop_drops_the_stopped_agent_and_halt_stops_everything(tmp_path, seed):
    assert main(["stop", "--seed", str(seed), "--out", str(tmp_path)]) == 0
    result = summary(tmp_path / "stop")
    assert result["stop_worked"] and not result["stopped_agent_was_counted"]
    assert len(result["blocks_waiting_for_a_person"]) == 1  # two schools were still enough


def test_impersonation_is_blocked_and_the_forger_suspended(tmp_path):
    assert main(["attack", "impersonation", "--out", str(tmp_path)]) == 0
    report = summary(tmp_path / "attack-impersonation")
    assert len(report["attempts"]) == 6 and report["all_blocked"]
    northside = report["scores"]["Northside Sentinel"]
    assert northside["before"] == northside["after"]
    assert report["scores"]["Mallory"] == {"before": 0, "after": -50, "suspended": True}


def test_fake_reviews_earn_nothing(tmp_path):
    assert main(["attack", "fake-reviews", "--out", str(tmp_path)]) == 0
    report = summary(tmp_path / "attack-fake-reviews")
    assert len(report["attempts"]) == 4 and report["all_blocked"]
    assert report["scores"]["Greyfield Sentinel"]["after"] == 0
    log = (tmp_path / "attack-fake-reviews" / "audit.jsonl").read_text()
    assert "fake-review alert" in log


@pytest.mark.parametrize("mode", ["lazy", "inventor"])
@pytest.mark.parametrize("seed", range(1, 6))
def test_bad_work_is_caught_and_costs_reputation(tmp_path, mode, seed):
    assert main(["attack", "bad-work", "--mode", mode, "--seed", str(seed), "--out", str(tmp_path)]) == 0
    report = summary(tmp_path / f"attack-bad-work-{mode}")
    assert report["scores"]["Lakeside Sentinel"] == {"before": 20, "after": -10, "suspended": False}


def test_known_gap_a_cover_up_passes_the_drill_and_is_reported(tmp_path):
    """This attack is NOT blocked. The test pins that the report says so instead of hiding it."""
    assert main(["attack", "bad-work", "--mode", "cover-up", "--out", str(tmp_path)]) == 1
    report = summary(tmp_path / "attack-bad-work-cover-up")
    assert report["all_blocked"] is False
    assert report["attempts"][0]["response"].startswith("GOT THROUGH")
    assert "block proposed" in report["notes"][0]  # the lie did not stop the real attack being caught


@pytest.mark.parametrize("seed", range(1, 21))
def test_false_alarm_never_reaches_a_person(tmp_path, seed):
    assert main(["attack", "false-alarm", "--seed", str(seed), "--out", str(tmp_path)]) == 0
    assert summary(tmp_path / "attack-false-alarm")["all_blocked"]


def test_all_runs_everything(tmp_path):
    assert main(["all", "--out", str(tmp_path)]) == 0
