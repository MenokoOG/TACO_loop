"""One independent random stream per purpose (section 2)."""

from enum import StrEnum
from hashlib import sha256
from random import Random


class Stream(StrEnum):
    WORLD = "world"
    CORRUPTION = "corruption"
    PROPOSER = "proposer"
    SIGNALS = "signals"
    HUMAN = "human"
    VERIFY = "verify"
    CONTROLLER = "controller"  # only random escalation reads it


def stream(seed: int, family: str, intensity: int, index: int, role: Stream, *extra: int) -> Random:
    key = (seed, str(family), intensity, index, str(role), *extra)
    return Random(int(sha256(repr(key).encode()).hexdigest()[:16], 16))


def clip(value: float) -> float:
    return min(1.0, max(0.0, value))
