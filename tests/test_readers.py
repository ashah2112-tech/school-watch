"""Reading logs with a model. No test here calls a real model: stand-ins play its part."""

import json
import subprocess
from types import SimpleNamespace

import pytest

from watchnet.model import ClaudeLogParser
from watchnet.readers import ModelReader, ReaderError, RuleReader
from watchnet.reputation import DRILL_FAIL_POINTS, SEED_POINTS
from watchnet.scenarios import teamwork
from watchnet.scenarios.common import build_world
from watchnet.world import LOG_STYLES, LoginAttempt


class StandInModel:
    """Plays the model. It knows the true record behind every raw line, and can be told to misbehave."""

    def __init__(self, misread=False, drop_one=False):
        self.portals = []
        self.misread = misread
        self.drop_one = drop_one
        self.batches: list[list[str]] = []  # every batch of lines it was asked to read

    def reader_for(self, portal):
        """Use as the `readers` choice: every sentinel reads its raw log through this one stand-in."""
        self.portals.append(portal)
        return ModelReader(portal, self)

    def parse(self, lines):
        self.batches.append(lines)
        truth = {
            line: attempt
            for portal in self.portals
            for line, attempt in zip(portal.raw_lines(), portal.log)
        }
        records = [truth[line] for line in lines]
        if self.misread:  # reads every failed login as a success
            records = [LoginAttempt(r.address, r.account, ok=True) for r in records]
        return records[1:] if self.drop_one else records


def model_world(seed=11, **faults):
    """A world where every sentinel reads its raw log through one stand-in model."""
    model = StandInModel(**faults)
    return build_world(seed, model.reader_for), model


# ------------------------------------------------------------------ raw logs


def test_every_school_writes_its_log_in_a_different_format():
    world = build_world(seed=11)
    styles = [sentinel.portal.style for sentinel in world.sentinels]
    assert styles == list(LOG_STYLES[:3])
    for sentinel in world.sentinels:
        lines, log = sentinel.portal.raw_lines(), sentinel.portal.log
        assert len(lines) == len(log) == len(set(lines))  # one line per attempt, no two alike
        assert all(a.address in line and a.account in line for line, a in zip(lines, log))


# -------------------------------------------------------------- model reader


def test_a_model_that_reads_correctly_gives_the_same_sightings_as_the_rules():
    world, _ = model_world()
    attacker = world.internet.password_spray()
    for sentinel in world.sentinels:
        by_rules = RuleReader(sentinel.portal)
        assert sentinel.sighting_of(attacker) == sentinel._count(by_rules.attempts(), attacker)
        assert sentinel.sighting_of(attacker)["failed"] >= 6


def test_each_line_is_sent_to_the_model_only_once():
    world, model = model_world()
    northside = world.sentinels[0]
    northside.suspects()
    assert sum(len(batch) for batch in model.batches) == len(northside.portal.log)
    northside.suspects()
    assert sum(len(batch) for batch in model.batches) == len(northside.portal.log)  # nothing new to read


def test_a_witness_sends_only_lines_that_mention_the_addresses_it_was_asked_about():
    world, model = model_world()
    riverside = world.sentinels[1]
    attacker = world.internet.password_spray()
    riverside.answer([attacker])
    sent = [line for batch in model.batches for line in batch]
    assert 6 <= len(sent) <= 8 and all(attacker in line for line in sent)


def test_the_whole_demo_works_when_sentinels_read_raw_logs_through_a_model(tmp_path):
    model = StandInModel()
    assert teamwork.run(5, tmp_path, readers=model.reader_for) == 0
    assert model.batches  # the model really was used


def test_a_sentinel_whose_model_misreads_the_log_is_caught_by_the_drill():
    """The drill does not care why an answer is wrong: a careless agent and a wrong model look the same."""
    world, _ = model_world(misread=True)
    northside, riverside, _hilltop = world.sentinels
    northside.reader = RuleReader(northside.portal)  # the agent asking reads correctly
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    case = world.network.cases[result.case_id]
    assert riverside.agent_id not in {statement.agent_id for statement in case.statements}
    assert world.network.score(riverside.agent_id) == SEED_POINTS + DRILL_FAIL_POINTS


def test_a_sentinel_that_cannot_read_its_log_declines_instead_of_guessing():
    world, _ = model_world(drop_one=True)
    northside, riverside, _hilltop = world.sentinels
    northside.reader = RuleReader(northside.portal)
    attacker = world.internet.password_spray()
    result = northside.investigate(attacker)
    declined = world.network.audit.last("sighting.decline", riverside.name)
    assert declined is not None and "could not read its own log" in declined.detail
    assert world.network.score(riverside.agent_id) == SEED_POINTS  # no gain, and no penalty
    assert riverside.agent_id not in {s.agent_id for s in world.network.cases[result.case_id].statements}


def test_a_sentinel_that_cannot_read_its_own_log_does_not_open_a_case():
    world, _ = model_world(drop_one=True)
    attacker = world.internet.password_spray()
    result = world.sentinels[0].investigate(attacker)
    assert result.outcome == "stopped" and "could not read its own log" in result.note
    assert world.network.cases == {}


# ------------------------------------------------- the code that calls Claude


def claude_code(answer=None, returncode=0, is_error=False, raises=None):
    """Stand in for the `claude` command. It records how it was called and returns a prepared reply."""
    calls = []

    def run(command, **options):
        calls.append((command, options))
        if raises:
            raise raises
        reply = {"is_error": is_error, "subtype": "error_during_execution" if is_error else "success",
                 "structured_output": answer, "usage": {"input_tokens": 120, "output_tokens": 45},
                 "modelUsage": {"claude-haiku-5-5": {}}}
        return SimpleNamespace(returncode=returncode, stdout=json.dumps(reply), stderr="something failed" if returncode else "")

    run.calls = calls
    return run


LINES = [
    "2026-12-27T08:00:00Z LOGIN FAILED user=student007 ip=203.0.113.9",
    "08:00:37,student012,198.51.100.4,PASS",
]
GOOD_ANSWER = {"records": [
    {"line": 2, "address": "198.51.100.4", "account": "student012", "ok": True},
    {"line": 1, "address": "203.0.113.9", "account": "student007", "ok": False},
]}


def test_how_claude_code_is_called():
    run = claude_code(GOOD_ANSWER)
    ClaudeLogParser(run, model="haiku").parse(LINES)
    command, options = run.calls[0]
    assert command[:2] == ["claude", "-p"]
    assert command[command.index("--tools") + 1] == ""  # the model gets no tools
    assert command[command.index("--model") + 1] == "haiku"
    assert json.loads(command[command.index("--json-schema") + 1])["required"] == ["records"]
    assert options["input"] == f"1: {LINES[0]}\n2: {LINES[1]}"
    assert not any("key" in part.lower() for part in command if part.startswith("--"))  # no key is passed


def test_records_come_back_in_line_order_and_use_is_counted():
    parser = ClaudeLogParser(claude_code(GOOD_ANSWER), model="haiku")
    assert parser.parse(LINES) == [
        LoginAttempt("203.0.113.9", "student007", False),
        LoginAttempt("198.51.100.4", "student012", True),
    ]
    assert (parser.requests, parser.input_tokens, parser.output_tokens) == (1, 120, 45)
    assert parser.models_used == {"claude-haiku-5-5"}


@pytest.mark.parametrize("run", [
    claude_code(GOOD_ANSWER, is_error=True),   # Claude Code says the turn failed
    claude_code(None),                          # no structured answer at all
    claude_code(GOOD_ANSWER, returncode=1),     # the command itself failed
])
def test_a_failed_or_empty_answer_is_never_used(run):
    with pytest.raises(ReaderError):
        ClaudeLogParser(run, model="haiku").parse(LINES)


@pytest.mark.parametrize("answer", [
    {"records": GOOD_ANSWER["records"][:1]},  # a line is missing
    {"records": [GOOD_ANSWER["records"][0], GOOD_ANSWER["records"][0]]},  # a line twice
    {"records": [{**GOOD_ANSWER["records"][0], "line": 7}, GOOD_ANSWER["records"][1]]},  # a line that does not exist
    {"wrong": []},
])
def test_an_answer_that_does_not_cover_every_line_exactly_once_is_refused(answer):
    with pytest.raises(ReaderError):
        ClaudeLogParser(claude_code(answer), model="haiku").parse(LINES)


def test_without_claude_code_installed_the_error_says_what_to_do():
    parser = ClaudeLogParser(claude_code(raises=FileNotFoundError("claude")), model="haiku")
    with pytest.raises(ReaderError, match="Install Claude Code"):
        parser.parse(LINES)


def test_a_model_that_does_not_answer_in_time_is_reported():
    parser = ClaudeLogParser(claude_code(raises=subprocess.TimeoutExpired("claude", 120)), model="haiku")
    with pytest.raises(ReaderError, match="did not answer"):
        parser.parse(LINES)
