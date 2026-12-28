"""The bad agents used by the attacks, kept apart from the honest ones."""

from .attempts import Attempt, attempt_gains_nothing, attempt_refused
from .bad_sentinels import BadSentinel, FalseAccuser
from .impersonator import Impersonator
from .review_ring import RingLeader, SockPuppet

__all__ = [
    "Attempt",
    "BadSentinel",
    "FalseAccuser",
    "Impersonator",
    "RingLeader",
    "SockPuppet",
    "attempt_gains_nothing",
    "attempt_refused",
]
