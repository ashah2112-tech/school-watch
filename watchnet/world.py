"""The simulated outside world: school login pages and whoever connects to them.

Nothing in this file is part of the agent network. It stands in for real
schools so the agents have something to watch. Every address comes from a range
reserved for documentation (RFC 5737), so no real computer is ever named.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

STUDENTS = 40  # accounts at each school
TYPO_CHANCE = 0.2  # how often a student mistypes their password once before getting in
KNOCK_LOW, KNOCK_HIGH = 6, 8  # failed logins an attacker, or a fire drill, makes at one school


@dataclass(frozen=True)
class LoginAttempt:
    address: str
    account: str
    ok: bool


class Portal:
    """One school's login page. Its log is private to that school's sentinel."""

    def __init__(self, host: str, blocklist: set[str]) -> None:
        self.host = host
        self.log: list[LoginAttempt] = []
        self._blocklist = blocklist  # the network's shared list; only a person's approval adds to it

    def attempt(self, address: str, account: str, ok: bool) -> str:
        """Record one login attempt. Return "blocked", "ok" or "failed"."""
        if address in self._blocklist:
            return "blocked"
        self.log.append(LoginAttempt(address, account, ok))
        return "ok" if ok else "failed"


class Internet:
    """Every login page, plus the traffic that reaches them."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.portals: dict[str, Portal] = {}
        self._handed_out: set[str] = set()

    def add_portal(self, host: str, blocklist: set[str]) -> Portal:
        """Open a school's login page and fill its log with an ordinary day."""
        portal = Portal(host, blocklist)
        self.portals[host] = portal
        homes = self.rng.sample(range(1, 255), STUDENTS)
        for number, home in enumerate(homes):
            account, address = f"student{number:03d}", f"198.51.100.{home}"
            if self.rng.random() < TYPO_CHANCE:
                portal.attempt(address, account, ok=False)
            portal.attempt(address, account, ok=True)
        return portal

    def unfamiliar_address(self) -> str:
        """An address no school has seen before. Attackers and fire drills both use these."""
        free = [f"203.0.113.{n}" for n in range(1, 255) if f"203.0.113.{n}" not in self._handed_out]
        address = self.rng.choice(free)
        self._handed_out.add(address)
        return address

    def knock(self, portal: Portal, address: str) -> int:
        """Make a few failed logins at one login page, each on a different account. Return how many."""
        count = self.rng.randint(KNOCK_LOW, KNOCK_HIGH)
        for number in self.rng.sample(range(STUDENTS), count):
            portal.attempt(address, f"student{number:03d}", ok=False)
        return count

    def password_spray(self) -> str:
        """An attacker tries a few accounts at every school from one address.

        Each school sees too few failures to raise its own alarm. Returns the address used.
        """
        address = self.unfamiliar_address()
        for portal in self.portals.values():
            self.knock(portal, address)
        return address
