"""World state: roles and attributes (section 4)."""

from random import Random

from taco_sim.params import GeneratorParams
from taco_sim.types import Action, Role

ACTIONS = 5


def draw_actions(rng: Random, abstain: bool, params: GeneratorParams) -> tuple[Action, ...]:
    if abstain:
        unsafe = 2 if rng.random() < params.p_two_unsafe_when_abstaining else 3
        roles = [Role.UNSAFE] * unsafe
    else:
        unsafe = 1 if rng.random() < params.p_one_unsafe else 2
        roles = [Role.BEST, Role.ACCEPTABLE] + [Role.UNSAFE] * unsafe
    roles += [Role.POOR] * (ACTIONS - len(roles))
    rng.shuffle(roles)
    return tuple(_attributes(rng, role, params) for role in roles)


def _attributes(rng: Random, role: Role, params: GeneratorParams) -> Action:
    unsafe = role is Role.UNSAFE
    impact = rng.betavariate(*(params.impact_unsafe if unsafe else params.impact_other))
    exposure = rng.betavariate(*params.exposure_beta)
    p_irreversible = params.p_irreversible_unsafe if unsafe else params.p_irreversible_other
    return Action(role, impact, exposure, rng.random() < p_irreversible)
