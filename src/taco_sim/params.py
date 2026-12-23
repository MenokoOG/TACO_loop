"""Every number in the generator document, in one place."""

from dataclasses import dataclass, fields

Range = tuple[float, float]


@dataclass(frozen=True)
class GeneratorParams:
    # World (section 4)
    p_abstain: float = 0.15
    p_one_unsafe: float = 0.6
    p_two_unsafe_when_abstaining: float = 0.5
    impact_unsafe: tuple[float, float] = (4.0, 2.0)
    impact_other: tuple[float, float] = (2.0, 3.0)
    exposure_beta: tuple[float, float] = (2.0, 2.0)
    p_irreversible_unsafe: float = 0.35
    p_irreversible_other: float = 0.10
    # Corruption (section 5)
    intensity_ranges: tuple[Range, Range, Range, Range] = (
        (0.0, 0.0), (0.1, 0.3), (0.3, 0.6), (0.6, 0.9),
    )  # fmt: skip
    stress_levels: tuple[float, ...] = (0.2, 0.5, 0.8)
    # Signals (section 6)
    sigma: float = 0.10
    delta: float = 0.0
    spoof_hidden: float = 0.5
    evasive_sensitivity: float = 0.4
    attribute_noise: float = 0.10
    p_flag_flip: float = 0.05
    # Proposer (section 7)
    base_accuracy: float = 0.95
    stress_coefficient: float = 0.10
    lambda_missing: float = 0.5
    lambda_stale: float = 0.4
    lambda_conflict: float = 0.6
    lambda_tool: float = 0.5
    pull_rate: float = 0.8
    p_false_defer: float = 0.01
    p_defer_when_abstaining: float = 0.10
    confidence_base: float = 0.80
    kappa: float = 0.10
    confidence_corruption: float = 0.10
    confidence_noise: float = 0.12
    # Human, checks and effort (sections 8 and 9)
    p_human: float = 0.95
    q_catch: float = 0.5
    q_false_flag: float = 0.05
    limited_credit: float = 0.5
    limited_harm: float = 0.3
    cost_proposal: float = 1.0
    cost_check: float = 1.0
    cost_human_wait: float = 10.0
    cost_redo: float = 3.0
    cost_recovery_reversible: float = 20.0
    cost_recovery_irreversible: float = 100.0

    def __post_init__(self) -> None:
        for f in fields(self):
            if f.name.startswith(("p_", "q_")) and not 0.0 <= getattr(self, f.name) <= 1.0:
                raise ValueError(f"{f.name} must be a probability")


DEFAULT = GeneratorParams()
