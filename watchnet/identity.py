"""Agent identity: signing keys, and agent IDs derived from public keys.

An agent's ID is a fingerprint of its public key, so an ID cannot be claimed
by anyone who does not hold the matching private key.
"""

from __future__ import annotations

import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class KeyPair:
    """An Ed25519 key pair. The private key never leaves this object."""

    def __init__(self) -> None:
        self._private = Ed25519PrivateKey.generate()

    @property
    def public_hex(self) -> str:
        raw = self._private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        return raw.hex()

    def sign(self, data: bytes) -> str:
        return self._private.sign(data).hex()


def agent_id_for(public_hex: str) -> str:
    """Return the agent ID that belongs to a public key."""
    return "agent-" + hashlib.sha256(bytes.fromhex(public_hex)).hexdigest()[:12]


def signature_is_valid(public_hex: str, data: bytes, signature_hex: str) -> bool:
    try:
        public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex))
        public_key.verify(bytes.fromhex(signature_hex), data)
    except (InvalidSignature, ValueError):
        return False
    return True
