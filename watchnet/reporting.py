"""Printing and saving results. Nothing in this file changes the network."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .attacks.attempts import Attempt
from .network import Network


@dataclass
class AttackReport:
    attack: str
    goal: str  # what the bad agent wanted
    attempts: list[Attempt]
    scores: dict[str, dict]  # agent name -> {"before", "after", "suspended"}
    notes: list[str] = field(default_factory=list)

    @property
    def all_blocked(self) -> bool:
        return all(attempt.blocked for attempt in self.attempts)

    def as_dict(self) -> dict:
        return {**asdict(self), "all_blocked": self.all_blocked}


def snapshot(network: Network, agents: list) -> dict[str, float]:
    """Remember the current scores of some agents, keyed by agent ID."""
    return {agent.agent_id: network.score(agent.agent_id) for agent in agents}


def score_changes(network: Network, before: dict[str, float]) -> dict[str, dict]:
    return {
        network.name_of(agent_id): {
            "before": old,
            "after": network.score(agent_id),
            "suspended": network.members[agent_id].suspended,
        }
        for agent_id, old in before.items()
    }


def heading(text: str) -> None:
    print(f"\n{text}\n{'-' * len(text)}")


def print_profiles(network: Network) -> None:
    for member in network.members.values():
        profile = member.profile
        status = "suspended" if member.suspended else "active"
        print(f"  {profile.name}  [{profile.agent_id}]  {status}, reputation {network.score(profile.agent_id):g}")
        print(f"      about:      {profile.description}")
        print(f"      owner:      {profile.owner}")
        print(f"      watches:    {profile.watches or 'nothing'}")
        print(f"      can do:     {', '.join(profile.skills) or 'nothing'}")
        print(f"      allowed to: {', '.join(profile.permissions) or 'nothing'}")


def print_timeline(network: Network, start: int = 0) -> None:
    for entry in network.audit.entries[start:]:
        print("  " + entry.describe())


def print_scores(scores: dict[str, dict]) -> None:
    for name, change in scores.items():
        suffix = "   (suspended)" if change["suspended"] else ""
        print(f"  {name:<20} {change['before']:g} -> {change['after']:g}{suffix}")


def print_attack_report(report: AttackReport) -> None:
    heading(f"ATTACK REPORT: {report.attack}")
    print(f"What the bad agent wanted: {report.goal}\n")
    for number, attempt in enumerate(report.attempts, start=1):
        print(f"  {number}. Tried:    {attempt.tried}")
        print(f"     Network:  {attempt.response}")
        print(f"     Result:   {'BLOCKED' if attempt.blocked else 'GOT THROUGH'}\n")
    print("Reputation, before -> after the attack")
    print_scores(report.scores)
    failed = sum(not attempt.blocked for attempt in report.attempts)
    total = len(report.attempts)
    if failed:
        print(f"\nVerdict: {failed} of {total} attempt(s) GOT THROUGH.")
    else:
        print(f"\nVerdict: {'both' if total == 2 else f'all {total}'} attempts blocked.")
    for note in report.notes:
        print(f"  Note: {note}")


def save_run(folder: Path, network: Network, summary: dict) -> None:
    """Save the full audit log and a summary of the run."""
    folder.mkdir(parents=True, exist_ok=True)
    network.audit.save(folder / "audit.jsonl")
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved the full log and summary to {folder}/")
