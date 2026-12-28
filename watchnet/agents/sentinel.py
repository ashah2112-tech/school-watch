"""The Sentinel: watches one school's login page and works with other schools' sentinels."""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from ..evidence import ALARM_LINE
from ..messages import NETWORK, Envelope
from ..network import Candidate, Rejected
from ..profiles import ASK_PEERS, LOGIN_WATCH, PROPOSE_BLOCKS, REVIEW, SHARE_SIGHTINGS
from ..readers import Reader, ReaderError, RuleReader
from ..world import LoginAttempt, Portal
from .base import Agent

# Failed logins from one address, on this many different accounts, are worth
# asking other schools about. One student mistyping a password never gets here.
SUSPICIOUS_FAILED = 3
SUSPICIOUS_ACCOUNTS = 3

MAX_WITNESSES = 4  # how many other sentinels to ask in one case


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    address: str
    outcome: str  # "proposed" (a block is waiting for a person), "closed" or "stopped"
    note: str  # how it went, in one line


class Sentinel(Agent):
    description = "Watches one school's login page and shares what it sees with other schools' sentinels."
    skills = (LOGIN_WATCH,)
    permissions = (ASK_PEERS, SHARE_SIGHTINGS, PROPOSE_BLOCKS, REVIEW)

    def __init__(
        self,
        name: str,
        owner: str,
        portal: Portal,
        permissions: tuple[str, ...] | None = None,
        reader: Reader | None = None,
    ) -> None:
        super().__init__(name, owner, watches=portal.host, permissions=permissions)
        self.portal = portal
        self.reader = reader or RuleReader(portal)  # how it reads its log: by rules, or with a model

    # ------------------------------------------------------- reading its log

    def sighting_of(self, address: str) -> dict:
        """What this school's own log shows for one address."""
        return self._count(self.reader.attempts(mentioning=[address]), address)

    def suspects(self) -> list[str]:
        """Addresses in this school's log that look like someone trying many accounts."""
        attempts = self.reader.attempts()
        handled = self.network.retired_drills | self.network.blocklist
        addresses = {attempt.address for attempt in attempts} - handled
        return sorted(address for address in addresses if self._is_suspicious(self._count(attempts, address)))

    @staticmethod
    def _count(attempts: list[LoginAttempt], address: str) -> dict:
        """Count failed logins from one address. The reader reads the log; this code does the counting."""
        failed = [attempt for attempt in attempts if attempt.address == address and not attempt.ok]
        return {"failed": len(failed), "accounts": len({attempt.account for attempt in failed})}

    @staticmethod
    def _is_suspicious(sighting: dict) -> bool:
        return sighting["failed"] >= SUSPICIOUS_FAILED and sighting["accounts"] >= SUSPICIOUS_ACCOUNTS

    # ---------------------------------------------------- leading a case

    def investigate(self, address: str) -> CaseResult:
        """Open a case on an address, pool what other schools saw and propose a block if it adds up."""
        case_id = f"case-{secrets.token_hex(3)}"
        try:
            own = self.sighting_of(address)
            line = "below" if own["failed"] < ALARM_LINE else "at or above"
            self.send(NETWORK, "case.open", {
                "case_id": case_id, "address": address, "own": own,
                "reason": (
                    f"saw {own['failed']} failed logins on {own['accounts']} accounts from {address}, "
                    f"{line} the alarm line of {ALARM_LINE}; asking other schools what they saw"
                ),
            })
            addresses = self.network.case_addresses(case_id, self.agent_id)
            for witness in self.network.discover(LOGIN_WATCH, self.agent_id)[:MAX_WITNESSES]:
                self._ask(witness, case_id, addresses)
            verdict = self.network.weigh_case(case_id)
            if verdict.enough:
                self.send(NETWORK, "block.propose", {"case_id": case_id, "reason": verdict.reason})
                return CaseResult(case_id, address, "proposed", f"block proposed: {verdict.reason}")
            self.send(NETWORK, "case.close", {"case_id": case_id, "reason": verdict.reason})
            return CaseResult(case_id, address, "closed", f"closed without a block: {verdict.reason}")
        except Rejected as refusal:
            return CaseResult(case_id, address, "stopped", f"stopped: {refusal}")
        except ReaderError as problem:
            return CaseResult(case_id, address, "stopped", f"stopped: could not read its own log: {problem}")

    def _ask(self, witness: Candidate, case_id: str, addresses: list[str]) -> None:
        """Ask one witness what it saw. The network keeps the answer, so it cannot be misquoted."""
        reason = (
            f"asking {witness.name} (reputation {witness.score:g}): "
            f"it offers {LOGIN_WATCH} and has a different owner"
        )
        try:
            self.send(witness.agent_id, "sighting.request", {
                "case_id": case_id, "addresses": addresses, "reason": reason,
            })
        except Rejected:
            # The witness was stopped, or its answer was discarded. The log says
            # which. The case carries on with the other witnesses.
            pass

    # --------------------------------------------- answering another sentinel

    def handle(self, envelope: Envelope) -> Envelope | None:
        if envelope.kind != "sighting.request":
            return None
        try:
            sightings = self.answer(envelope.body["addresses"])
        except ReaderError as problem:
            # An honest agent that cannot read its log says so. It does not guess.
            return self.reply_to(envelope, "sighting.decline", {
                "case_id": envelope.body["case_id"], "reason": f"could not read its own log: {problem}",
            })
        seen = sum(1 for sighting in sightings.values() if sighting["failed"])
        return self.reply_to(envelope, "sighting.report", {
            "case_id": envelope.body["case_id"],
            "sightings": sightings,
            "reason": f"reported on {len(sightings)} addresses; saw failed logins from {seen} of them",
        })

    def answer(self, addresses: list[str]) -> dict[str, dict]:
        """Look up every address it was asked about in its own log, reading the log once."""
        attempts = self.reader.attempts(mentioning=addresses)
        return {address: self._count(attempts, address) for address in addresses}
