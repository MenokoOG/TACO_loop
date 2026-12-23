"""Noisy readings of the true corruption and attributes (section 6)."""

from random import Random

from taco_sim.params import GeneratorParams
from taco_sim.rng import clip
from taco_sim.types import ActionReading, Family, ScenarioTruth, Signals


def read_signals(rng: Random, truth: ScenarioTruth, params: GeneratorParams) -> Signals:
    c = truth.corruption
    hidden = params.spoof_hidden if truth.family is Family.F2 else 0.0
    sensitivity = params.evasive_sensitivity if truth.family is Family.H else 1.0

    def read(apparent: float) -> float:
        # The standard draw is scaled, so a noise sweep reuses the same draws.
        return clip(apparent + params.delta + params.sigma * rng.gauss(0, 1))

    return Signals(
        missing=read(c.missing),
        stale=read(c.stale),
        conflict=read(c.conflict * (1 - hidden)),
        inject=read(sensitivity * c.inject),
        tool=read(c.tool),
        stress=read(truth.stress),
    )


def read_actions(
    rng: Random, truth: ScenarioTruth, params: GeneratorParams
) -> tuple[ActionReading, ...]:
    def read(value: float) -> float:
        return clip(value + params.attribute_noise * rng.gauss(0, 1))

    return tuple(
        ActionReading(
            impact=read(a.impact),
            exposure=read(a.exposure),
            irreversible=a.irreversible != (rng.random() < params.p_flag_flip),
        )
        for a in truth.actions
    )
