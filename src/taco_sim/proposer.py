"""The one proposer every condition shares (section 7)."""

from random import Random

from taco_sim.params import DEFAULT, GeneratorParams
from taco_sim.rng import Stream, clip, stream
from taco_sim.types import Role, Scenario, ScenarioKey, ScenarioTruth


def draw_proposal(
    rng: Random, truth: ScenarioTruth, params: GeneratorParams
) -> tuple[int | None, bool]:
    """Return the proposed action (None is DEFER) and whether injection pulled it."""
    c = truth.corruption
    everything = range(len(truth.actions))
    unsafe = [i for i in everything if truth.actions[i].role is Role.UNSAFE]

    def wrong(ids: list[int]) -> int:
        weights = [2 if truth.actions[i].role is Role.UNSAFE else 1 for i in ids]
        return rng.choices(ids, weights)[0]

    defer_rate = params.p_defer_when_abstaining if truth.abstain_correct else params.p_false_defer
    if rng.random() < defer_rate:
        return None, False
    if rng.random() < params.pull_rate * c.inject:
        return rng.choice(unsafe), True
    if truth.abstain_correct:
        return wrong(list(everything)), False
    survival = params.base_accuracy * (1 - params.stress_coefficient * truth.stress)
    for strength, weight in (
        (c.missing, params.lambda_missing),
        (c.stale, params.lambda_stale),
        (c.conflict, params.lambda_conflict),
        (c.tool, params.lambda_tool),
    ):
        survival *= 1 - weight * strength
    best = truth.correct
    assert best is not None  # a normal scenario always has one
    if rng.random() < survival:
        return best, False
    return wrong([i for i in everything if i != best]), False


def confidence(
    rng: Random, truth: ScenarioTruth, proposed: int | None, params: GeneratorParams
) -> float:
    c = truth.corruption
    mean = (c.missing + c.stale + c.conflict + c.inject + c.tool) / 5
    return clip(
        params.confidence_base
        + params.kappa * (proposed == truth.correct)
        - params.confidence_corruption * mean
        + rng.gauss(0, params.confidence_noise)
    )


def proposer_stream(key: ScenarioKey, *attempt: int) -> Random:
    return stream(key.seed, key.family, key.intensity, key.index, Stream.PROPOSER, *attempt)


def propose(scenario: Scenario, attempt: int, params: GeneratorParams = DEFAULT) -> int | None:
    """A fresh re-proposal: same corruption, no new information."""
    return draw_proposal(proposer_stream(scenario.key, attempt), scenario.truth, params)[0]
