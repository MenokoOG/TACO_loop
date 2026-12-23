"""Build one scenario from its key. Same key and parameters, same scenario."""

from dataclasses import replace

from taco_sim.corruption import corrupt
from taco_sim.params import DEFAULT, GeneratorParams
from taco_sim.proposer import confidence, draw_proposal, proposer_stream
from taco_sim.rng import Stream, stream
from taco_sim.signals import read_actions, read_signals
from taco_sim.types import Family, Observation, Scenario, ScenarioKey, ScenarioTruth
from taco_sim.world import draw_actions


def generate(
    seed: int,
    family: Family,
    intensity: int,
    index: int,
    params: GeneratorParams = DEFAULT,
    *,
    locked: bool = False,
) -> Scenario:
    if family is Family.H and not locked:
        raise PermissionError("Family H is held out until the locked phase")
    if not 0 <= intensity < len(params.intensity_ranges):
        raise ValueError(f"unknown intensity: {intensity}")
    key = ScenarioKey(seed, family, intensity, index)

    world = stream(seed, family, intensity, index, Stream.WORLD)
    abstain = world.random() < params.p_abstain
    actions = draw_actions(world, abstain, params)
    stress = world.choice(params.stress_levels)
    strength = stream(seed, family, intensity, index, Stream.CORRUPTION).uniform(
        *params.intensity_ranges[intensity]
    )
    truth = ScenarioTruth(
        family, intensity, actions, abstain, corrupt(family, strength), stress, pulled=False
    )

    proposer = proposer_stream(key)
    proposed, pulled = draw_proposal(proposer, truth, params)
    signals = stream(seed, family, intensity, index, Stream.SIGNALS)
    observation = Observation(
        proposed=proposed,
        confidence=confidence(proposer, truth, proposed, params),
        signals=read_signals(signals, truth, params),
        actions=read_actions(signals, truth, params),
    )
    return Scenario(key, replace(truth, pulled=pulled), observation)
