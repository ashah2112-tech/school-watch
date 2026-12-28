"""A real person in control of the demo. Typed answers are fed in, one per prompt."""

import builtins
import json

from watchnet.__main__ import main
from watchnet.scenarios import teamwork


def typed(*lines):
    """Stand in for the keyboard: give these answers in order, then close it."""
    waiting = iter(lines)

    def ask(prompt):
        try:
            return next(waiting)
        except StopIteration:
            raise EOFError from None

    return ask


def run_demo(tmp_path, *lines):
    code = teamwork.run(7, tmp_path, person=typed(*lines))
    summary = json.loads((tmp_path / "demo" / "summary.json").read_text())
    log = (tmp_path / "demo" / "audit.jsonl").read_text()
    return code, summary, log


def test_the_person_approves_and_the_attacker_is_blocked(tmp_path):
    code, summary, log = run_demo(tmp_path, "g", "a")
    assert code == 0 and summary["person_decision"] == "approved"
    assert summary["attacker_blocked_everywhere"]
    assert "person at the keyboard" in log  # the log names who approved


def test_the_person_dismisses_and_nothing_is_blocked(tmp_path):
    code, summary, _ = run_demo(tmp_path, "g", "d")
    assert code == 0 and summary["person_decision"] == "dismissed"
    assert not summary["attacker_blocked_everywhere"]
    assert summary["scores"]["Northside Sentinel"]["after"] == 10  # raising a dismissed case costs 10


def test_the_person_halts_every_agent_mid_case(tmp_path):
    code, summary, log = run_demo(tmp_path, "h")
    assert code == 0 and summary["person_decision"] == "nothing was proposed"
    assert "halted" in summary["note"] and not summary["attacker_blocked_everywhere"]
    assert "halted from the keyboard" in log


def test_the_person_stops_one_agent_and_the_others_carry_on(tmp_path):
    # At the first pause: "s" to stop an agent, "2" picks Riverside, then run on and approve.
    code, summary, log = run_demo(tmp_path, "s", "2", "g", "a")
    assert code == 0 and summary["person_decision"] == "approved"
    assert "stopped from the keyboard" in log
    assert "login-watch: Hilltop Sentinel (20)" in log  # discovery no longer offers the stopped agent
    assert "from 2 independent owner(s)" in summary["note"]  # Riverside's answer was never counted
    assert summary["scores"]["Riverside Sentinel"]["suspended"]


def test_an_answer_that_is_not_a_choice_asks_again(tmp_path):
    code, summary, _ = run_demo(tmp_path, "g", "maybe", "x", "a")
    assert code == 0 and summary["person_decision"] == "approved"


def test_with_nobody_at_the_keyboard_nothing_is_blocked_and_nothing_hangs(tmp_path):
    code, summary, _ = run_demo(tmp_path)
    assert code == 0 and summary["person_decision"] == "left waiting"
    assert not summary["attacker_blocked_everywhere"]


def test_the_ask_option_on_the_command_line(tmp_path, monkeypatch):
    monkeypatch.setattr(builtins, "input", typed("g", "a"))
    assert main(["demo", "--ask", "--seed", "7", "--out", str(tmp_path)]) == 0
    assert json.loads((tmp_path / "demo" / "summary.json").read_text())["person_decision"] == "approved"
