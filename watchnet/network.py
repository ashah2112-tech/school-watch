"""The network hub: member registry, message checks, case ledger and reputation.

Every message between agents passes through `Network.send`. That is the one
place where identity, permissions and case rules are enforced, and where the
audit log is written.

Agents can only *propose* a block. `approve_block` and `dismiss_block` are for
a person, and nothing reaches the shared blocklist without `approve_block`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Callable

from . import audit as log
from .drills import DrillService
from .evidence import Case, Statement, Verdict, weigh
from .identity import agent_id_for, signature_is_valid
from .messages import NETWORK, Envelope
from .profiles import ASK_PEERS, PROPOSE_BLOCKS, REVIEW, SHARE_SIGHTINGS, Profile
from .reputation import (
    CASE_CONFIRMED_POINTS,
    CASE_DISMISSED_POINTS,
    DRILL_FAIL_POINTS,
    DRILL_PASS_POINTS,
    FORGERY_POINTS,
    REVIEW_POINTS,
    SEED_POINTS,
    ReputationBook,
)

# The permission an agent needs before it may send each kind of message.
PERMISSION_FOR = {
    "case.open": ASK_PEERS,
    "sighting.request": ASK_PEERS,
    "case.close": ASK_PEERS,
    "sighting.report": SHARE_SIGHTINGS,
    "sighting.decline": SHARE_SIGHTINGS,
    "block.propose": PROPOSE_BLOCKS,
    "review": REVIEW,
}

# Flag an agent for a person to look at after this many reviews from accounts
# that have earned no trust.
FAKE_REVIEW_ALERT_AT = 3

Handler = Callable[[Envelope], "Envelope | None"]
FollowUp = Callable[[], None]


class Rejected(Exception):
    """The network refused a message or action. The text says why."""

    def __init__(self, reason: str, unverified: bool = False, then: FollowUp | None = None) -> None:
        super().__init__(reason)
        self.unverified = unverified  # True when the sender could not be proven
        self.then = then  # a penalty to apply once the refusal has been logged


@dataclass
class Member:
    profile: Profile
    public_key: str
    handler: Handler | None
    suspended: bool = False


@dataclass(frozen=True)
class Candidate:
    """One result of a discovery search."""

    agent_id: str
    name: str
    owner: str
    score: float


class Network:
    def __init__(self, drills: DrillService) -> None:
        self.audit = log.AuditLog()
        self.book = ReputationBook()
        self.drills = drills
        self.members: dict[str, Member] = {}
        self.cases: dict[str, Case] = {}
        self.blocklist: set[str] = set()  # addresses every school refuses; a person approves each one
        self.retired_drills: set[str] = set()  # drill addresses of finished cases, safe to reveal
        self.halted = False
        self._used_nonces: set[tuple[str, str]] = set()
        self._reviews: set[tuple[str, str]] = set()  # (reviewer, subject) pairs
        self._untrusted_reviews: dict[str, int] = {}  # subject -> count

    # ------------------------------------------------------------ membership

    def register(self, profile: Profile, public_key: str, handler: Handler | None = None) -> None:
        problem = self._registration_problem(profile, public_key)
        if problem:
            self.audit.record(f'unregistered "{profile.name}"', "register", log.REJECTED, detail=problem)
            raise Rejected(problem)
        self.members[profile.agent_id] = Member(profile, public_key, handler)
        detail = (
            f"owner: {profile.owner}; can do: {', '.join(profile.skills) or 'nothing'}; "
            f"allowed to: {', '.join(profile.permissions) or 'nothing'}"
        )
        self.audit.record(profile.name, "register", log.OK, detail=detail)

    def _registration_problem(self, profile: Profile, public_key: str) -> str | None:
        if profile.agent_id != agent_id_for(public_key):
            return "an agent ID must be the fingerprint of the agent's own public key"
        if profile.agent_id in self.members:
            return "this agent is already registered"
        taken = {member.profile.name.strip().lower() for member in self.members.values()}
        if profile.name.strip().lower() in taken:
            return f'the name "{profile.name}" is already taken'
        return None

    def name_of(self, agent_id: str) -> str:
        member = self.members.get(agent_id)
        return member.profile.name if member else agent_id

    def score(self, agent_id: str) -> float:
        return self.book.score(agent_id)

    # --------------------------------------------------------- human control

    def vouch(self, agent_id: str, by: str) -> None:
        """A person vouches for an agent. This is where trust in the network starts."""
        self.audit.record(by, "vouch", log.CONTROL, target=self.name_of(agent_id))
        self._adjust(agent_id, SEED_POINTS, f"vouched for by {by}")

    def suspend(self, agent_id: str, by: str, reason: str) -> None:
        """Stop one agent: it can no longer send, receive or be discovered."""
        self.members[agent_id].suspended = True
        self.audit.record(by, "suspend", log.CONTROL, target=self.name_of(agent_id), detail=reason)

    def resume(self, agent_id: str, by: str, reason: str) -> None:
        self.members[agent_id].suspended = False
        self.audit.record(by, "resume", log.CONTROL, target=self.name_of(agent_id), detail=reason)

    def halt(self, by: str, reason: str) -> None:
        """Stop every agent at once: no message is accepted until `unhalt`."""
        self.halted = True
        self.audit.record(by, "halt", log.CONTROL, detail=reason)

    def unhalt(self, by: str, reason: str) -> None:
        self.halted = False
        self.audit.record(by, "unhalt", log.CONTROL, detail=reason)

    def pending_blocks(self) -> list[Case]:
        """The blocks agents have proposed that are waiting for a person."""
        return [case for case in self.cases.values() if case.state == "proposed"]

    def approve_block(self, case_id: str, by: str) -> None:
        """A person confirms a proposed block. Only now does every school refuse the address."""
        case = self._proposed_case(case_id)
        case.state = "approved"
        self.blocklist.add(case.address)
        self.retired_drills.update(case.drill.addresses)
        self.audit.record(by, "approve block", log.CONTROL, target=case.address, detail=weigh(case.statements).reason)
        self._adjust(case.requester, CASE_CONFIRMED_POINTS, f"raised {case_id}, which a person confirmed")

    def dismiss_block(self, case_id: str, by: str, reason: str) -> None:
        """A person rejects a proposed block as a false alarm."""
        case = self._proposed_case(case_id)
        case.state = "dismissed"
        self.retired_drills.update(case.drill.addresses)
        self.audit.record(by, "dismiss block", log.CONTROL, target=case.address, detail=reason)
        self._adjust(case.requester, CASE_DISMISSED_POINTS, f"raised {case_id}, which a person dismissed")

    def _proposed_case(self, case_id: str) -> Case:
        case = self.cases.get(case_id)
        if case is None or case.state != "proposed":
            raise ValueError(f"{case_id} is not a block waiting for approval")
        return case

    # -------------------------------------------------------------- discovery

    def discover(self, skill: str, asked_by: str) -> list[Candidate]:
        """Rank the agents that could help `asked_by` with `skill`, best reputation first.

        Left out: the asker, anyone sharing its owner, suspended agents and
        agents whose reputation has fallen below 0.
        """
        found = [
            Candidate(agent_id, member.profile.name, member.profile.owner, self.score(agent_id))
            for agent_id, member in self.members.items()
            if skill in member.profile.skills
            and self._independent(agent_id, asked_by)
            and not member.suspended
            and self.score(agent_id) >= 0
        ]
        found.sort(key=lambda candidate: candidate.score, reverse=True)
        listing = ", ".join(f"{c.name} ({c.score:g})" for c in found) or "nobody"
        self.audit.record(self.name_of(asked_by), "discover", log.OK, detail=f"{skill}: {listing}")
        return found

    def _independent(self, first: str, second: str) -> bool:
        """True when two agents are different and have different owners."""
        return first != second and self.members[first].profile.owner != self.members[second].profile.owner

    # --------------------------------------------------------------- messages

    def send(self, envelope: Envelope) -> Envelope | None:
        """Check and deliver a message. Return the recipient's reply, also checked.

        Raises `Rejected` if the message, or the reply to it, breaks a rule.
        """
        self._accept(envelope)
        if envelope.recipient == NETWORK:
            return None
        recipient = self.members[envelope.recipient]
        reply = recipient.handler(envelope) if recipient.handler else None
        if reply is not None:
            self._accept(reply)
        return reply

    def _accept(self, envelope: Envelope) -> None:
        try:
            self._authenticate(envelope)
            self._authorize(envelope)
            follow_up = self._apply(envelope)
        except Rejected as refusal:
            self._record_refusal(envelope, refusal)
            raise
        self.audit.record(
            self.name_of(envelope.sender),
            envelope.kind,
            log.OK,
            target=self.name_of(envelope.recipient),
            detail=str(envelope.body.get("reason", "")),
            envelope=asdict(envelope),
        )
        if follow_up:
            follow_up()  # reputation changes, logged after the message that caused them

    def _record_refusal(self, envelope: Envelope, refusal: Rejected) -> None:
        claimed = self.name_of(envelope.sender)
        actor = f"someone posing as {claimed}" if refusal.unverified else claimed
        self.audit.record(actor, str(envelope.kind), log.REJECTED,
                          target=self.name_of(envelope.recipient), detail=str(refusal))
        if refusal.then:
            refusal.then()

    def _authenticate(self, envelope: Envelope) -> None:
        """Prove the message really comes from its stated sender, and is fresh."""
        if self.halted:
            raise Rejected("the network is halted by its operator")
        sender = self.members.get(envelope.sender)
        if sender is None or not isinstance(envelope.body, dict):
            raise Rejected("unknown sender or malformed message", unverified=True)
        if not signature_is_valid(sender.public_key, envelope.signing_bytes(), envelope.signature):
            raise self._bad_signature(envelope, sender.profile.name)
        if (envelope.sender, envelope.nonce) in self._used_nonces:
            raise Rejected("replay: this signed message has already been used once", unverified=True)
        self._used_nonces.add((envelope.sender, envelope.nonce))
        if sender.suspended:
            raise Rejected(f"{sender.profile.name} is suspended")

    def _bad_signature(self, envelope: Envelope, claimed: str) -> Rejected:
        """Build the refusal for a bad signature, with a penalty if the forger can be traced."""
        forger = next(
            (agent_id for agent_id, member in self.members.items()
             if signature_is_valid(member.public_key, envelope.signing_bytes(), envelope.signature)),
            None,
        )
        if forger is None:
            return Rejected(f"bad signature: not signed with {claimed}'s key", unverified=True)

        def punish() -> None:
            self._adjust(forger, FORGERY_POINTS, f"forged a message in {claimed}'s name")
            self.suspend(forger, by=NETWORK, reason="caught forging another agent's signature")

        reason = f"forged signature: signed with {self.name_of(forger)}'s key, not {claimed}'s"
        return Rejected(reason, unverified=True, then=punish)

    def _authorize(self, envelope: Envelope) -> None:
        """Check the sender's owner allows this action and the recipient can take it."""
        needed = PERMISSION_FOR.get(envelope.kind)
        if needed is None:
            raise Rejected(f"unknown kind of message: {envelope.kind!r}")
        sender = self.members[envelope.sender].profile
        if needed not in sender.permissions:
            raise Rejected(f"{sender.name}'s owner has not given it the '{needed}' permission")
        if envelope.recipient != NETWORK:
            recipient = self.members.get(envelope.recipient)
            if recipient is None:
                raise Rejected("unknown recipient")
            if recipient.suspended:
                raise Rejected(f"{recipient.profile.name} is suspended")

    def _apply(self, envelope: Envelope) -> FollowUp | None:
        """Update the case ledger for an accepted message."""
        handlers = {
            "case.open": self._on_case_open,
            "sighting.request": self._on_sighting_request,
            "sighting.report": self._on_sighting_report,
            "sighting.decline": self._on_sighting_decline,
            "block.propose": self._on_block_propose,
            "case.close": self._on_case_close,
            "review": self._on_review,
        }
        try:
            return handlers[envelope.kind](envelope)
        except (KeyError, TypeError) as error:
            raise Rejected(f"malformed {envelope.kind} message: {error!r}") from error

    # ------------------------------------------------------------- case rules

    def _on_case_open(self, envelope: Envelope) -> None:
        case_id, address = envelope.body["case_id"], envelope.body["address"]
        if case_id in self.cases:
            raise Rejected("a case with this ID already exists")
        own = self._statement(envelope.sender, envelope.body["own"])
        case = Case(case_id, envelope.sender, address, self.drills.run())
        case.statements.append(own)
        self.cases[case_id] = case

    def case_addresses(self, case_id: str, asked_by: str) -> list[str]:
        """The addresses a requester must ask its witnesses about: the suspect plus two hidden drills."""
        case = self.cases.get(case_id)
        if case is None or case.requester != asked_by:
            raise Rejected("only the agent that opened a case may see its address list")
        return case.addresses()

    def weigh_case(self, case_id: str) -> Verdict:
        return weigh(self.cases[case_id].statements)

    def _on_sighting_request(self, envelope: Envelope) -> None:
        case = self._case_for(envelope)
        witness = self.members[envelope.recipient].profile
        if not self._independent(witness.agent_id, case.requester):
            raise Rejected("a witness must have a different owner from the agent asking")
        if SHARE_SIGHTINGS not in witness.permissions:
            raise Rejected(f"{witness.name}'s owner does not let it share sightings")
        if witness.agent_id in case.asked:
            raise Rejected(f"{witness.name} has already been asked in this case")
        if sorted(envelope.body["addresses"]) != case.addresses():
            raise Rejected("a question must cover exactly the addresses the network issued for the case")
        case.asked.append(witness.agent_id)

    def _on_sighting_report(self, envelope: Envelope) -> FollowUp:
        case = self._answered_case(envelope)
        witness = envelope.sender
        sightings = envelope.body["sightings"]
        if not isinstance(sightings, dict):
            raise Rejected("malformed answer: sightings must be listed by address")
        if not case.drill.passed_by(self.members[witness].profile.watches, sightings):
            raise Rejected(
                "failed a hidden fire drill, so its whole answer is discarded",
                then=lambda: self._adjust(witness, DRILL_FAIL_POINTS, f"failed the fire drill hidden in {case.case_id}"),
            )
        case.statements.append(self._statement(witness, sightings[case.address]))
        return lambda: self._score_drill_pass(case, witness)

    def _on_sighting_decline(self, envelope: Envelope) -> None:
        """A witness says it cannot answer. Nothing is counted and no reputation changes."""
        self._answered_case(envelope)

    def _answered_case(self, envelope: Envelope) -> Case:
        """Find the open question a witness is replying to, and mark it as answered."""
        case = self.cases.get(envelope.body["case_id"])
        witness = envelope.sender
        if case is None or case.state != "open" or witness not in case.asked or witness in case.answered:
            raise Rejected("this answer does not match an open question")
        case.answered.append(witness)
        return case

    def _on_block_propose(self, envelope: Envelope) -> FollowUp:
        case = self._case_for(envelope)
        verdict = weigh(case.statements)
        if not verdict.enough:
            raise Rejected(f"not enough evidence to propose a block: {verdict.reason}")
        case.state = "proposed"
        return lambda: self.audit.record(
            NETWORK, "block waiting", log.ALERT, target=case.address,
            detail="proposed by agents; nothing is blocked until a person approves",
        )

    def _on_case_close(self, envelope: Envelope) -> None:
        case = self._case_for(envelope)
        case.state = "closed"
        self.retired_drills.update(case.drill.addresses)

    def _case_for(self, envelope: Envelope) -> Case:
        """Find the open case a message is about. Only the agent that opened it may act on it."""
        case = self.cases.get(envelope.body["case_id"])
        if case is None:
            raise Rejected("unknown case")
        if case.requester != envelope.sender:
            raise Rejected(f"only the agent that opened a case may send {envelope.kind}")
        if case.state != "open":
            raise Rejected(f"the case is '{case.state}', so {envelope.kind} is out of order")
        return case

    def _statement(self, agent_id: str, sighting: dict) -> Statement:
        """Turn a reported sighting into a statement, weighted by the agent's trust right now."""
        failed, accounts = sighting["failed"], sighting["accounts"]
        if type(failed) is not int or type(accounts) is not int or not 0 <= accounts <= failed:
            raise Rejected("a sighting needs whole numbers, with no more accounts than failed logins")
        owner = self.members[agent_id].profile.owner
        return Statement(agent_id, owner, failed, accounts, self.book.weight(agent_id))

    # ------------------------------------------------------------- reputation

    def _score_drill_pass(self, case: Case, witness: str) -> None:
        weight = self.book.weight(case.requester)
        self._adjust(
            witness,
            DRILL_PASS_POINTS * weight,
            f"answered {case.case_id} and passed its hidden fire drill; the agent asking carries weight {weight:g}",
        )

    def _on_review(self, envelope: Envelope) -> FollowUp:
        reviewer, subject, stars = envelope.sender, envelope.body["subject"], envelope.body["stars"]
        if subject not in self.members:
            raise Rejected("unknown agent under review")
        if subject == reviewer:
            raise Rejected("an agent cannot review itself")
        if not self._independent(reviewer, subject):
            raise Rejected("an agent cannot review another agent with the same owner")
        if type(stars) is not int or not 1 <= stars <= 5:
            raise Rejected("stars must be a whole number from 1 to 5")
        if (reviewer, subject) in self._reviews:
            raise Rejected(f"{self.name_of(reviewer)} has already reviewed {self.name_of(subject)}")
        self._reviews.add((reviewer, subject))
        return lambda: self._score_review(reviewer, subject, stars)

    def _score_review(self, reviewer: str, subject: str, stars: int) -> None:
        weight = self.book.weight(reviewer)
        self._adjust(
            subject,
            (stars - 3) * REVIEW_POINTS * weight,
            f"{stars}-star review from {self.name_of(reviewer)}, who carries weight {weight:g}",
        )
        if weight == 0:
            count = self._untrusted_reviews.get(subject, 0) + 1
            self._untrusted_reviews[subject] = count
            if count == FAKE_REVIEW_ALERT_AT:
                self.audit.record(
                    NETWORK, "fake-review alert", log.ALERT, target=self.name_of(subject),
                    detail=f"{count} reviews from accounts that have earned no trust; flagged for a person to look at",
                )

    def _adjust(self, agent_id: str, delta: float, reason: str) -> None:
        """Apply a reputation change and log it. A zero change is logged too, with its reason."""
        if delta:
            change = f"{delta:+g} -> {self.book.add(agent_id, delta, reason):g}"
        else:
            change = f"no change ({self.score(agent_id):g})"
        self.audit.record(self.name_of(agent_id), "reputation", log.SCORE, detail=f"{change}: {reason}")
