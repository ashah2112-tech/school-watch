"""Reputation: one score per agent, where every point traces back to an event.

Two ideas make the score hard to cheat:

1. Points are earned by answering questions that contain a hidden fire drill,
   which the network itself marks. Nobody's opinion is involved.
2. A gain only counts as far as the network already trusts the agent that asked
   (its "weight"). Accounts that have earned nothing have weight 0, so anything
   they hand out is worth 0.
"""

from __future__ import annotations

from dataclasses import dataclass

SEED_POINTS = 20.0  # granted once, when the human operator vouches for an agent
DRILL_PASS_POINTS = 10.0  # answered a question and got its hidden drill right
DRILL_FAIL_POINTS = -30.0  # got the drill wrong: one bad answer costs three good ones
CASE_CONFIRMED_POINTS = 5.0  # raised a case that a person confirmed
CASE_DISMISSED_POINTS = -10.0  # raised a case that a person dismissed as a false alarm
FORGERY_POINTS = -50.0  # caught signing a message in another agent's name
REVIEW_POINTS = 2.0  # per star above or below 3
FULL_WEIGHT_AT = 20.0  # the score at which an agent's word counts in full


@dataclass(frozen=True)
class ReputationEvent:
    agent_id: str
    delta: float
    reason: str


class ReputationBook:
    def __init__(self) -> None:
        self.events: list[ReputationEvent] = []

    def add(self, agent_id: str, delta: float, reason: str) -> float:
        """Record a change and return the agent's new score."""
        self.events.append(ReputationEvent(agent_id, delta, reason))
        return self.score(agent_id)

    def score(self, agent_id: str) -> float:
        return sum(event.delta for event in self.events if event.agent_id == agent_id)

    def weight(self, agent_id: str) -> float:
        """How much this agent's word counts, from 0 (nothing earned) to 1."""
        return max(0.0, min(1.0, self.score(agent_id) / FULL_WEIGHT_AT))
