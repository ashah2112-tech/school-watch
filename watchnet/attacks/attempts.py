"""Run one attack attempt and record what really happened.

Nothing here decides the outcome in advance: "blocked" is worked out from how
the network responded, so an attack that gets through is reported as such.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..network import Network, Rejected


@dataclass(frozen=True)
class Attempt:
    tried: str  # what the bad agent did
    response: str  # how the network responded
    blocked: bool


def attempt_refused(tried: str, action: Callable[[], object]) -> Attempt:
    """For an action the network should refuse outright."""
    try:
        action()
    except Rejected as refusal:
        return Attempt(tried, f"refused: {refusal}", blocked=True)
    return Attempt(tried, "ACCEPTED: the network did not refuse this", blocked=False)


def attempt_gains_nothing(tried: str, action: Callable[[], object], network: Network, agent_id: str) -> Attempt:
    """For an action the network may accept, but which should earn the bad agent nothing."""
    before = network.score(agent_id)
    try:
        action()
    except Rejected as refusal:
        return Attempt(tried, f"refused: {refusal}", blocked=True)
    gained = network.score(agent_id) - before
    if gained > 0:
        return Attempt(tried, f"GOT THROUGH: reputation rose by {gained:g}", blocked=False)
    last_change = network.audit.last("reputation", network.name_of(agent_id))
    why = last_change.detail if last_change else "no reputation change was recorded"
    return Attempt(tried, f"accepted, but worth nothing: {why}", blocked=True)
