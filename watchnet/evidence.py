"""Cases and the rule that decides when pooled evidence is enough to propose a block."""

from __future__ import annotations

from dataclasses import dataclass, field

from .drills import Drill

ALARM_LINE = 10  # counted failed logins needed before a block can be proposed
WITNESS_CAP = 6  # the most one owner's agents can add, so no single owner reaches the line alone
# Independent owners that must each have seen something. With the numbers above the cap
# already forces two owners; this rule keeps that true if the numbers are ever changed.
MIN_WITNESSES = 2


@dataclass(frozen=True)
class Statement:
    """One sentinel's signed statement of what it saw from the suspect address."""

    agent_id: str
    owner: str
    failed: int  # failed logins it saw
    accounts: int  # different accounts those attempts were on
    weight: float  # how far the network trusted this agent when it spoke


@dataclass(frozen=True)
class Verdict:
    total: float
    witnesses: int
    enough: bool
    reason: str


def weigh(statements: list[Statement]) -> Verdict:
    """Pool the statements and decide whether they justify proposing a block."""
    counted = counted_per_owner(statements)
    total = sum(counted.values())
    enough = total >= ALARM_LINE and len(counted) >= MIN_WITNESSES
    reason = (
        f"{total:g} failed logins counted (at most {WITNESS_CAP} per owner) from {len(counted)} independent owner(s); "
        f"a block needs {ALARM_LINE} from at least {MIN_WITNESSES}"
    )
    return Verdict(total, len(counted), enough, reason)


def counted_per_owner(statements: list[Statement]) -> dict[str, float]:
    """How much each owner adds to the total. Owners that add nothing are left out.

    Each statement is capped, then scaled by the trust in the agent that made
    it. The cap is applied again per owner, so registering several agents does
    not let one owner count for more.
    """
    per_owner: dict[str, float] = {}
    for statement in statements:
        share = min(statement.failed, WITNESS_CAP) * statement.weight
        per_owner[statement.owner] = min(WITNESS_CAP, per_owner.get(statement.owner, 0.0) + share)
    return {owner: amount for owner, amount in per_owner.items() if amount > 0}


@dataclass
class Case:
    """An investigation into one address. States: open -> proposed -> approved or dismissed, or open -> closed."""

    case_id: str
    requester: str
    address: str
    drill: Drill
    state: str = "open"
    statements: list[Statement] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)  # witnesses the requester has asked
    answered: list[str] = field(default_factory=list)  # witnesses whose answer has arrived

    def addresses(self) -> list[str]:
        """The suspect and the two drill addresses, in an order that gives nothing away."""
        return sorted([self.address, *self.drill.addresses])
