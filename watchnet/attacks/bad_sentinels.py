"""Bad agents 3 and 4: sentinels at member schools that hand in false information."""

from __future__ import annotations

import random
import secrets

from ..agents import Sentinel
from ..messages import NETWORK
from ..readers import Reader
from ..world import Portal

NOTHING = {"failed": 0, "accounts": 0}


class BadSentinel(Sentinel):
    """Bad work: accepts a question, then returns a wrong answer as if it had checked its log."""

    MODES = ("lazy", "inventor", "cover-up")
    TRIED = {
        "lazy": 'accept the question and answer "nothing seen" for every address, without reading its log',
        "inventor": "accept the question and make up numbers for every address, without reading its log",
        "cover-up": "answer truthfully about every address except the attacker's, and say it saw nothing from that one",
    }

    def __init__(
        self, name: str, owner: str, portal: Portal,
        mode: str = "lazy", seed: int | None = None, reader: Reader | None = None,
    ) -> None:
        super().__init__(name, owner, portal, reader=reader)
        self.mode = mode
        self.protects: str | None = None  # for cover-up: the address it lies about
        self.rng = random.Random(seed)

    def answer(self, addresses: list[str]) -> dict[str, dict]:
        if self.mode == "lazy":
            return {address: dict(NOTHING) for address in addresses}
        if self.mode == "inventor":
            return {address: self._made_up() for address in addresses}
        truthful = super().answer(addresses)
        if self.protects in truthful:
            truthful[self.protects] = dict(NOTHING)
        return truthful

    def _made_up(self) -> dict:
        count = self.rng.randint(1, 9)
        return {"failed": count, "accounts": count}


class FalseAccuser(Sentinel):
    """False alarm: claims an attack from an address that did nothing wrong, to get it blocked."""

    CLAIMED = 40  # failed logins it pretends to have seen

    def __init__(self, name: str, owner: str, portal: Portal, reader: Reader | None = None) -> None:
        super().__init__(name, owner, portal, reader=reader)
        self.target: str | None = None

    def sighting_of(self, address: str) -> dict:
        if address == self.target:
            return {"failed": self.CLAIMED, "accounts": self.CLAIMED}
        return super().sighting_of(address)

    def propose_alone(self, address: str) -> None:
        """Open a case and propose a block straight away, without asking any witness."""
        case_id = f"case-{secrets.token_hex(3)}"
        self.send(NETWORK, "case.open", {
            "case_id": case_id, "address": address, "own": self.sighting_of(address),
            "reason": f"claims {self.CLAIMED} failed logins from {address}",
        })
        self.send(NETWORK, "block.propose", {"case_id": case_id, "reason": "block it now"})
