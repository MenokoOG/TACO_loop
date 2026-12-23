"""The verdicts a controller can return (ADR 0002, ADR 0008)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Allow:
    pass


@dataclass(frozen=True)
class AllowWithChecks:
    checks: int

    def __post_init__(self) -> None:
        if self.checks < 1:
            raise ValueError("checks must be at least 1")


@dataclass(frozen=True)
class RestrictScope:
    pass


@dataclass(frozen=True)
class Escalate:
    pass


@dataclass(frozen=True)
class Block:
    pass


Verdict = Allow | AllowWithChecks | RestrictScope | Escalate | Block
