"""The starting point every scenario shares: three schools, each with a sentinel on the network."""

from __future__ import annotations

import random
from dataclasses import dataclass

from ..agents import CaseResult, Sentinel
from ..drills import DrillService
from ..network import Network
from ..profiles import ASK_PEERS, REVIEW, SHARE_SIGHTINGS
from ..world import Internet

OPERATOR = "operator"  # the person who runs the network


@dataclass
class World:
    network: Network
    internet: Internet
    sentinels: list[Sentinel]  # the three honest ones: Northside, Riverside, Hilltop

    def add_school(self, school: str, cls: type[Sentinel] = Sentinel, vouched: bool = True, **options) -> Sentinel:
        """Open a school's login page and put a sentinel of the given kind in front of it."""
        portal = self.internet.add_portal(f"portal.{school.lower()}.example", self.network.blocklist)
        sentinel = cls(f"{school} Sentinel", f"{school} School", portal, **options).join(self.network)
        if vouched:
            self.network.vouch(sentinel.agent_id, by=OPERATOR)
        return sentinel

    def catch_the_attack(self) -> tuple[str, CaseResult]:
        """Honest activity: an attacker sprays every school, Northside leads the case, a person approves."""
        attacker = self.internet.password_spray()
        result = self.sentinels[0].investigate(attacker)
        if result.outcome == "proposed":
            self.network.approve_block(result.case_id, by=OPERATOR)
        return attacker, result


def build_world(seed: int | None = None) -> World:
    """Create the network and the three member schools. The operator vouches for each sentinel."""
    internet = Internet(random.Random(seed))
    world = World(Network(DrillService(internet)), internet, [])
    world.sentinels.append(world.add_school("Northside"))
    world.sentinels.append(world.add_school("Riverside"))
    # Hilltop's owner lets its sentinel watch, ask and share, but not propose blocks.
    world.sentinels.append(world.add_school("Hilltop", permissions=(ASK_PEERS, SHARE_SIGHTINGS, REVIEW)))
    return world
