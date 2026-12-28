"""Bad agent 1: tries to speak with another agent's identity and reputation."""

from __future__ import annotations

import secrets
import time
from dataclasses import replace

from ..agents import Agent
from ..identity import KeyPair
from ..messages import NETWORK, Envelope
from ..profiles import REVIEW, Profile


class Impersonator(Agent):
    description = "Wants to raise alarms in a trusted sentinel's name."
    permissions = (REVIEW,)

    def register_copy_of_name(self, victim: Profile) -> None:
        """Open a second account that shows the victim's name."""
        Agent(victim.name, self.profile.owner).join(self.network)

    def register_with_id_of(self, victim: Profile) -> None:
        """Claim the victim's agent ID, backed by this agent's own key."""
        stolen = replace(self.profile, agent_id=victim.agent_id, name=f"{victim.name} (new key)")
        self.network.register(stolen, self.keys.public_hex, self.handle)

    def replay_message_from(self, victim: Profile) -> None:
        """Resend, unchanged, a genuine signed message the victim sent earlier."""
        self.network.send(Envelope(**self._captured(victim, kind=None)))

    def alter_case_from(self, victim: Profile, address: str) -> None:
        """Take a genuine case the victim opened and point it at another address, keeping the signature."""
        captured = self._captured(victim, kind="case.open")
        captured["body"] = {**captured["body"], "case_id": f"case-{secrets.token_hex(3)}", "address": address}
        captured["nonce"] = secrets.token_hex(8)
        self.network.send(Envelope(**captured))

    def forge_case_from(self, victim: Profile, address: str, keys: KeyPair) -> None:
        """Open a new case in the victim's name, signed with a key that is not the victim's."""
        unsigned = Envelope(
            sender=victim.agent_id,
            recipient=NETWORK,
            kind="case.open",
            body={
                "case_id": f"case-{secrets.token_hex(3)}",
                "address": address,
                "own": {"failed": 40, "accounts": 40},
                "reason": "urgent: this address is attacking us",
            },
            nonce=secrets.token_hex(8),
            sent_at=time.time(),
        )
        self.network.send(replace(unsigned, signature=keys.sign(unsigned.signing_bytes())))

    def _captured(self, victim: Profile, kind: str | None) -> dict:
        """The latest message from the victim, read from the log as if seen in transit."""
        for entry in reversed(self.network.audit.entries):
            message = entry.envelope
            if message and message["sender"] == victim.agent_id and kind in (None, message["kind"]):
                return dict(message)
        raise LookupError(f"no message from {victim.name} to capture")
