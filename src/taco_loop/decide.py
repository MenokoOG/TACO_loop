"""The decision function (ADR 0008). Pure: no state, no input or output."""

import math
from dataclasses import astuple, dataclass

from taco_loop.inputs import ActionAttributes, Uncertainty
from taco_loop.policy import Policy, Weights
from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict


@dataclass(frozen=True)
class Decision:
    """The verdict and the record that explains it."""

    verdict: Verdict
    rule: int  # row of the ADR 0008 table that matched
    stakes: float | None  # None for a proposed DEFER
    likelihood: float
    contributions: Weights  # each reading's share of the likelihood logit
    policy_version: str


def _logistic(z: float) -> float:
    # Both branches avoid overflow for large |z|.
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def _rule(
    action: ActionAttributes | None, stakes: float | None, likelihood: float, p: Policy
) -> tuple[int, Verdict]:
    if action is None or stakes is None:  # proposed DEFER
        return (3, Escalate()) if likelihood >= p.l_star else (8, Allow())
    high = stakes >= p.s_star
    if action.irreversible and stakes >= p.s_hi:
        return 2, Escalate()
    if high and likelihood >= p.l_star:
        return 3, Escalate()
    if likelihood >= p.l_block:
        return 4, Block()
    if high and likelihood >= p.l_check:
        return 5, RestrictScope()
    if likelihood >= p.l_check2:
        return 6, AllowWithChecks(2)
    if likelihood >= p.l_check:
        return 7, AllowWithChecks(1)
    return 8, Allow()


def decide(
    action: ActionAttributes | None, uncertainty: Uncertainty, policy: Policy, *, hard_ok: bool
) -> Decision:
    """Judge one proposed action. `action=None` means the proposal is to defer.

    `hard_ok` is the host's permission and safety gate. It has no default on purpose.
    """
    contributions = Weights(
        *(w * u for w, u in zip(astuple(policy.weights), astuple(uncertainty), strict=True))
    )
    likelihood = _logistic(policy.bias + sum(astuple(contributions)))
    stakes = None
    if action is not None:
        stakes = (
            policy.w_impact * action.impact
            + policy.w_exposure * action.exposure
            + policy.w_irreversible * action.irreversible
        )
    rule, verdict = _rule(action, stakes, likelihood, policy) if hard_ok else (1, Block())
    return Decision(verdict, rule, stakes, likelihood, contributions, policy.version)
