"""What every agent has in common: a key pair, a profile, and signed messaging."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..identity import KeyPair, agent_id_for
from ..messages import NETWORK, Envelope, seal
from ..profiles import Profile

if TYPE_CHECKING:
    from ..network import Network


class Agent:
    # Subclasses say what they can do and what their owner allows by default.
    description = ""
    skills: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()

    def __init__(
        self, name: str, owner: str, watches: str = "", permissions: tuple[str, ...] | None = None
    ) -> None:
        """`permissions` lets an owner allow less (or more) than the default for this kind of agent."""
        self.keys = KeyPair()
        self.profile = Profile(
            agent_id_for(self.keys.public_hex),
            name,
            owner,
            self.description,
            self.skills,
            self.permissions if permissions is None else permissions,
            watches,
        )
        self.network: Network | None = None

    @property
    def agent_id(self) -> str:
        return self.profile.agent_id

    @property
    def name(self) -> str:
        return self.profile.name

    def join(self, network: Network):
        """Register with a network. Only the public key is shared."""
        network.register(self.profile, self.keys.public_hex, self.handle)
        self.network = network
        return self

    def send(self, recipient: str, kind: str, body: dict) -> Envelope | None:
        """Sign a message, send it through the network and return the reply."""
        return self.network.send(seal(self.keys, self.agent_id, recipient, kind, body))

    def reply_to(self, request: Envelope, kind: str, body: dict) -> Envelope:
        return seal(self.keys, self.agent_id, request.sender, kind, body)

    def review(self, subject_id: str, stars: int, reason: str) -> None:
        self.send(NETWORK, "review", {"subject": subject_id, "stars": stars, "reason": reason})

    def handle(self, envelope: Envelope) -> Envelope | None:
        """Respond to a message from another agent. The base agent says nothing."""
        return None
