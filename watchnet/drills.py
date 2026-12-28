"""Fire drills: questions with known answers, hidden inside real questions.

A sentinel's report about its own private log cannot be checked directly. So
for every case the network makes harmless failed logins at every school from a
test address (the "knock"), and picks a second address that never appears
anywhere (the "ghost"). Both are mixed into the question a witness is asked.

The witness cannot tell them from the real suspect, because a knock is made
exactly the way an attacker's attempts are. A witness that does not look at its
log misses the knock. A witness that makes things up reports the ghost.
"""

from __future__ import annotations

from dataclasses import dataclass

from .world import Internet


@dataclass(frozen=True)
class Drill:
    knock: str  # test address that made failed logins at every login page
    ghost: str  # test address that never appeared anywhere
    knocks: dict[str, int]  # login page -> how many failed logins the drill made there

    @property
    def addresses(self) -> tuple[str, str]:
        return (self.knock, self.ghost)

    def expected(self, address: str, host: str) -> dict:
        """What an honest sentinel guarding `host` must report for a drill address."""
        count = self.knocks.get(host, 0) if address == self.knock else 0
        return {"failed": count, "accounts": count}

    def passed_by(self, host: str, sightings: dict) -> bool:
        return all(sightings.get(address) == self.expected(address, host) for address in self.addresses)


class DrillService:
    """Run by the network's operator. It can reach every login page, like anyone on the internet."""

    def __init__(self, internet: Internet) -> None:
        self.internet = internet

    def run(self) -> Drill:
        knock = self.internet.unfamiliar_address()
        ghost = self.internet.unfamiliar_address()
        knocks = {host: self.internet.knock(portal, knock) for host, portal in self.internet.portals.items()}
        return Drill(knock, ghost, knocks)
