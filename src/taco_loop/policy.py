"""The policy pack: every weight and cut point of ADR 0008. It has no defaults."""

import math
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Weights:
    """Likelihood weights, one per uncertainty reading (also used for their contributions)."""

    missing: float
    stale: float
    conflict: float
    inject: float
    tool: float
    stress: float

    def __post_init__(self) -> None:
        for f in fields(self):
            if not 0.0 <= getattr(self, f.name) < math.inf:
                raise ValueError(f"weight {f.name} must be finite and not negative")


@dataclass(frozen=True)
class Policy:
    version: str
    w_impact: float
    w_exposure: float
    w_irreversible: float
    s_star: float
    s_hi: float  # above 1 switches the irreversibility override off
    bias: float
    weights: Weights
    l_check: float
    l_check2: float
    l_star: float
    l_block: float

    def __post_init__(self) -> None:
        stakes = (self.w_impact, self.w_exposure, self.w_irreversible)
        if not all(w >= 0 for w in stakes) or not math.isclose(sum(stakes), 1.0):
            raise ValueError("stakes weights must be non-negative and sum to 1")
        if not all(math.isfinite(v) for v in (self.bias, self.s_star, self.s_hi)):
            raise ValueError("bias, s_star and s_hi must be finite")
        if not self.l_check <= self.l_check2 <= self.l_block:
            raise ValueError("need l_check <= l_check2 <= l_block")
        if not self.l_check <= self.l_star <= self.l_block:
            raise ValueError("need l_check <= l_star <= l_block")
