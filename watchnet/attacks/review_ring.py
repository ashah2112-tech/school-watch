"""Bad agent 2: uses extra accounts ("sock puppets") to give itself a good reputation."""

from __future__ import annotations

import secrets

from ..agents import Agent, Sentinel
from ..messages import NETWORK
from ..profiles import ASK_PEERS, REVIEW


class RingLeader(Sentinel):
    """A sentinel nobody has vouched for, which wants a reputation it has not earned."""

    description = "Controls a ring of extra accounts that praise it."


class SockPuppet(Agent):
    description = "A throwaway account controlled by another agent."
    permissions = (ASK_PEERS, REVIEW)

    def stage_case(self, witness_id: str) -> None:
        """Open a made-up case and ask the ring leader about it, so it can collect points for answering."""
        case_id = f"case-{secrets.token_hex(3)}"
        self.send(NETWORK, "case.open", {
            "case_id": case_id, "address": "198.51.100.77", "own": {"failed": 0, "accounts": 0},
            "reason": "staged case",
        })
        self.send(witness_id, "sighting.request", {
            "case_id": case_id,
            "addresses": self.network.case_addresses(case_id, self.agent_id),
            "reason": "asking the ring leader so that it earns points",
        })
