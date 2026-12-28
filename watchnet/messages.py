"""Signed messages. Everything agents say to each other travels in an Envelope."""

from __future__ import annotations

import json
import secrets
import time
from dataclasses import asdict, dataclass, replace

from .identity import KeyPair

NETWORK = "network"  # recipient for messages addressed to the network itself


@dataclass(frozen=True)
class Envelope:
    sender: str
    recipient: str
    kind: str
    body: dict
    nonce: str  # random and single-use, so a copied message cannot be replayed
    sent_at: float
    signature: str = ""

    def signing_bytes(self) -> bytes:
        """The exact bytes the signature covers: every field except the signature."""
        fields = asdict(self)
        del fields["signature"]
        return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()


def seal(keys: KeyPair, sender: str, recipient: str, kind: str, body: dict) -> Envelope:
    """Build an envelope and sign it with the sender's private key."""
    unsigned = Envelope(sender, recipient, kind, body, secrets.token_hex(8), time.time())
    return replace(unsigned, signature=keys.sign(unsigned.signing_bytes()))
