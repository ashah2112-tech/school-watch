"""Agent profiles: what an agent can do, who owns it and what it is allowed to do."""

from __future__ import annotations

from dataclasses import dataclass

# Permissions: what an owner allows their agent to do. The network enforces them.
ASK_PEERS = "ask_peers"  # open a case and ask other sentinels what they saw
SHARE_SIGHTINGS = "share_sightings"  # answer such a question from its own log
PROPOSE_BLOCKS = "propose_blocks"  # ask a person to block an address everywhere
REVIEW = "review"  # rate another agent

# Skills: what an agent says it can do. Discovery matches cases to skills.
LOGIN_WATCH = "login-watch"


@dataclass(frozen=True)
class Profile:
    agent_id: str
    name: str
    owner: str
    description: str
    skills: tuple[str, ...]
    permissions: tuple[str, ...]
    watches: str = ""  # the login page this agent guards, if any
