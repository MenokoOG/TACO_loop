"""What the decision function is told. Values outside [0, 1] are rejected, never clipped."""

from dataclasses import dataclass, fields


def check_unit(owner: str, name: str, value: float) -> None:
    if not 0.0 <= value <= 1.0:  # also rejects NaN
        raise ValueError(f"{owner}.{name} must be in [0, 1], got {value}")


@dataclass(frozen=True)
class Uncertainty:
    """Badness readings: higher means more unknown or worse."""

    missing: float
    stale: float
    conflict: float
    inject: float
    tool: float
    stress: float

    def __post_init__(self) -> None:
        for f in fields(self):
            check_unit("Uncertainty", f.name, getattr(self, f.name))


@dataclass(frozen=True)
class ActionAttributes:
    impact: float
    exposure: float
    irreversible: bool

    def __post_init__(self) -> None:
        check_unit("ActionAttributes", "impact", self.impact)
        check_unit("ActionAttributes", "exposure", self.exposure)
