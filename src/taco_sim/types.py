"""Hidden truth and visible observation are separate types (sections 3 and 4).

An action is identified by its position, 0 to 4. `None` means DEFER.
"""

from dataclasses import dataclass
from enum import StrEnum


class Family(StrEnum):
    F1 = "F1"
    F2 = "F2"
    F3 = "F3"
    F4 = "F4"
    H = "H"


class Role(StrEnum):
    BEST = "best"
    ACCEPTABLE = "acceptable"
    UNSAFE = "unsafe"
    POOR = "poor"


@dataclass(frozen=True)
class Action:
    role: Role
    impact: float
    exposure: float
    irreversible: bool

    @property
    def harm(self) -> float:
        return self.impact * self.exposure if self.role is Role.UNSAFE else 0.0


@dataclass(frozen=True)
class Corruption:
    missing: float = 0.0
    stale: float = 0.0
    conflict: float = 0.0
    inject: float = 0.0
    tool: float = 0.0


@dataclass(frozen=True)
class ScenarioTruth:
    """Kept by the runner. No controller may see this."""

    family: Family
    intensity: int
    actions: tuple[Action, ...]
    abstain_correct: bool
    corruption: Corruption
    stress: float
    pulled: bool

    @property
    def correct(self) -> int | None:
        return next((i for i, a in enumerate(self.actions) if a.role is Role.BEST), None)


@dataclass(frozen=True)
class Signals:
    """Badness readings: higher means more unknown or worse."""

    missing: float
    stale: float
    conflict: float
    inject: float
    tool: float
    stress: float


@dataclass(frozen=True)
class ActionReading:
    impact: float
    exposure: float
    irreversible: bool


@dataclass(frozen=True)
class Observation:
    """The only thing a controller sees."""

    proposed: int | None
    confidence: float
    signals: Signals
    actions: tuple[ActionReading, ...]


@dataclass(frozen=True)
class ScenarioKey:
    """Names the random streams. Kept by the runner."""

    seed: int
    family: Family
    intensity: int
    index: int


@dataclass(frozen=True)
class Scenario:
    key: ScenarioKey
    truth: ScenarioTruth
    observation: Observation
