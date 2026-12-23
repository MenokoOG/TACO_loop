"""Fitted models: the score for B4 and B5, and TACO's likelihood (spec section 5)."""

import math
from collections.abc import Sequence
from dataclasses import astuple, dataclass

from taco_loop import Weights
from taco_sim.controllers.fit import fit_logistic
from taco_sim.params import GeneratorParams
from taco_sim.types import Observation, Role, Scenario


def features(obs: Observation) -> tuple[float, ...]:
    """Six signals, three attribute readings, then irreversible times each of the other eight."""
    impact = exposure = irreversible = 0.0
    if obs.proposed is not None:
        reading = obs.actions[obs.proposed]
        impact, exposure = reading.impact, reading.exposure
        irreversible = float(reading.irreversible)
    signals: tuple[float, ...] = astuple(obs.signals)
    others = (*signals, impact, exposure)
    return (*signals, impact, exposure, irreversible, *(irreversible * v for v in others))


@dataclass(frozen=True)
class ScoreModel:
    bias: float
    weights: tuple[float, ...]

    def score(self, x: tuple[float, ...]) -> float:
        z = self.bias + sum(w * v for w, v in zip(self.weights, x, strict=True))
        return 1 / (1 + math.exp(-max(min(z, 35.0), -35.0)))


def _wrong(scenario: Scenario) -> bool:
    return scenario.observation.proposed != scenario.truth.correct


def _cost(scenario: Scenario, params: GeneratorParams) -> float:
    """What executing a wrong proposal costs. A right one weighs one proposal."""
    proposed = scenario.observation.proposed
    if not _wrong(scenario):
        return params.cost_proposal
    if proposed is None or scenario.truth.actions[proposed].role is not Role.UNSAFE:
        return params.cost_redo
    if scenario.truth.actions[proposed].irreversible:
        return params.cost_recovery_irreversible
    return params.cost_recovery_reversible


def fit_score(dev: Sequence[Scenario], params: GeneratorParams) -> ScoreModel:
    bias, weights = fit_logistic(
        [features(s.observation) for s in dev],
        [_wrong(s) for s in dev],
        weights=[_cost(s, params) for s in dev],
    )
    return ScoreModel(bias, weights)


def fit_likelihood(dev: Sequence[Scenario]) -> tuple[float, Weights]:
    """TACO's `b0` and `w_k`: unweighted, signals only, weights not negative."""
    bias, weights = fit_logistic(
        [astuple(s.observation.signals) for s in dev],
        [_wrong(s) for s in dev],
        nonnegative=True,
    )
    return bias, Weights(*weights)
