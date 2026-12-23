"""T0 and its ablations T1 to T4. The library has no experiment switches."""

import math
from dataclasses import astuple, replace

from taco_loop import ActionAttributes, Decision, Policy, Uncertainty, Weights, decide
from taco_loop.verdicts import Allow, AllowWithChecks, RestrictScope, Verdict
from taco_sim.controllers import Controller
from taco_sim.types import Observation


def _decide(obs: Observation, policy: Policy) -> Decision:
    action = None
    if obs.proposed is not None:
        reading = obs.actions[obs.proposed]
        action = ActionAttributes(reading.impact, reading.exposure, reading.irreversible)
    # The simulator has no permission layer, so the hard gate is always open.
    return decide(action, Uncertainty(*astuple(obs.signals)), policy, hard_ok=True)


def taco(policy: Policy) -> Controller:  # T0
    return lambda obs, draw: _decide(obs, policy).verdict


def without_checks(policy: Policy) -> Controller:  # T1
    def controller(obs: Observation, draw: float) -> Verdict:
        verdict = _decide(obs, policy).verdict
        return Allow() if isinstance(verdict, AllowWithChecks) else verdict

    return controller


def without_restrict(policy: Policy) -> Controller:  # T2
    def controller(obs: Observation, draw: float) -> Verdict:
        decision = _decide(obs, policy)
        if not isinstance(decision.verdict, RestrictScope):
            return decision.verdict
        return AllowWithChecks(2 if decision.likelihood >= policy.l_check2 else 1)

    return controller


def without_override(policy: Policy) -> Controller:  # T3
    return taco(replace(policy, s_hi=2.0))  # stakes never exceed 1


def without_uncertainty(policy: Policy, base_rate: float) -> Controller:  # T4
    bias = math.log(base_rate / (1 - base_rate))
    return taco(replace(policy, bias=bias, weights=Weights(0, 0, 0, 0, 0, 0)))
