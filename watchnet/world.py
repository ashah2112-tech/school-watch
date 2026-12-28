"""The simulated outside world: school login pages and whoever connects to them.

Nothing in this file is part of the agent network. It stands in for real
schools so the agents have something to watch. Every address comes from a range
reserved for documentation (RFC 5737), so no real computer is ever named.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass

STUDENTS = 40  # accounts at each school
TYPO_CHANCE = 0.2  # how often a student mistypes their password once before getting in
KNOCK_LOW, KNOCK_HIGH = 6, 8  # failed logins an attacker, or a fire drill, makes at one school
LOG_STYLES = ("keyvalue", "syslog", "json", "csv")  # every school's login page writes its log differently


@dataclass(frozen=True)
class LoginAttempt:
    address: str
    account: str
    ok: bool


class Portal:
    """One school's login page. Its log is private to that school's sentinel."""

    def __init__(self, host: str, blocklist: set[str], style: str = LOG_STYLES[0]) -> None:
        self.host = host
        self.style = style  # the text format of this school's log
        self.log: list[LoginAttempt] = []
        self._blocklist = blocklist  # the network's shared list; only a person's approval adds to it

    def attempt(self, address: str, account: str, ok: bool) -> str:
        """Record one login attempt. Return "blocked", "ok" or "failed"."""
        if address in self._blocklist:
            return "blocked"
        self.log.append(LoginAttempt(address, account, ok))
        return "ok" if ok else "failed"

    def raw_lines(self) -> list[str]:
        """The log as the text lines this school's login page would write, one per attempt."""
        return [_render(self.style, position, attempt) for position, attempt in enumerate(self.log)]


def _render(style: str, position: int, attempt: LoginAttempt) -> str:
    """Write one attempt as a line of text in a school's own format. The clock is made up."""
    seconds = 8 * 3600 + position * 37
    clock = f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"
    address, account, ok = attempt.address, attempt.account, attempt.ok
    if style == "keyvalue":
        return f"2026-12-27T{clock}Z LOGIN {'OK' if ok else 'FAILED'} user={account} ip={address}"
    if style == "syslog":
        return f"Dec 27 {clock} portal auth[412]: {'Accepted' if ok else 'Failed'} password for {account} from {address}"
    if style == "json":
        return json.dumps({"time": clock, "event": "login", "result": "success" if ok else "denied",
                           "account": account, "client": address})
    return f"{clock},{account},{address},{'PASS' if ok else 'FAIL'}"


class Internet:
    """Every login page, plus the traffic that reaches them."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.portals: dict[str, Portal] = {}
        self._handed_out: set[str] = set()

    def add_portal(self, host: str, blocklist: set[str]) -> Portal:
        """Open a school's login page and fill its log with an ordinary day."""
        portal = Portal(host, blocklist, style=LOG_STYLES[len(self.portals) % len(LOG_STYLES)])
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
