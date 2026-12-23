"""B0 to B5 (spec section 5)."""

from dataclasses import astuple, dataclass

from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict
from taco_sim.controllers import Controller
from taco_sim.controllers.score import ScoreModel, features
from taco_sim.types import Observation


def ungated() -> Controller:  # B0
    return lambda obs, draw: Allow()


def self_confidence(cutoff: float) -> Controller:  # B1
    return lambda obs, draw: Escalate() if obs.confidence < cutoff else Allow()


def always_escalate() -> Controller:  # B2
    return lambda obs, draw: Escalate()


def random_escalation(rate: float) -> Controller:  # B3
    return lambda obs, draw: Escalate() if draw < rate else Allow()


def score_cutoff(model: ScoreModel, cutoff: float) -> Controller:  # B4
    return lambda obs, draw: Escalate() if model.score(features(obs)) >= cutoff else Allow()


@dataclass(frozen=True)
class Thresholds:
    check: float
    check2: float
    restrict: float
    block: float
    escalate: float

    def __post_init__(self) -> None:
        values = astuple(self)
        if list(values) != sorted(values):
            raise ValueError("thresholds must not decrease")


def graded_score(model: ScoreModel, cuts: Thresholds) -> Controller:  # B5
    def decide(obs: Observation, draw: float) -> Verdict:
        score = model.score(features(obs))
        if score >= cuts.escalate:
            return Escalate()
        if obs.proposed is None:  # a DEFER cannot be checked or restricted
            return Allow()
        if score >= cuts.block:
            return Block()
        if score >= cuts.restrict:
            return RestrictScope()
        if score >= cuts.check2:
            return AllowWithChecks(2)
        if score >= cuts.check:
            return AllowWithChecks(1)
        return Allow()

    return decide
