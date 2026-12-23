"""The ADR 0008 control law."""

import math
from dataclasses import fields, replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from taco_loop import ActionAttributes, Policy, Uncertainty, Weights, decide
from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict

POLICY = Policy(
    version="test",
    w_impact=0.4, w_exposure=0.2, w_irreversible=0.4,
    s_star=0.5, s_hi=0.65,
    bias=0.0, weights=Weights(1, 0, 0, 0, 0, 0),
    l_check=0.55, l_check2=0.6, l_star=0.65, l_block=0.7,
)  # fmt: skip
CALM = Uncertainty(0, 0, 0, 0, 0, 0)
LOW = ActionAttributes(0.1, 0.1, False)
unit = st.floats(0, 1)
uncertainties = st.builds(Uncertainty, unit, unit, unit, unit, unit, unit)
actions = st.builds(ActionAttributes, unit, unit, st.booleans())


@st.composite
def policies(draw: st.DrawFn) -> Policy:
    l_check, l_check2, l_block = sorted(draw(st.lists(unit, min_size=3, max_size=3)))
    a, b, c = draw(st.lists(st.floats(0.01, 1), min_size=3, max_size=3))
    weight = st.floats(0, 8)
    return Policy(
        version="random",
        w_impact=a / (a + b + c), w_exposure=b / (a + b + c), w_irreversible=c / (a + b + c),
        s_star=draw(unit), s_hi=draw(unit),
        bias=draw(st.floats(-6, 6)),
        weights=draw(st.builds(Weights, *[weight] * 6)),
        l_check=l_check, l_check2=l_check2,
        l_star=draw(st.floats(l_check, l_block)), l_block=l_block,
    )  # fmt: skip


def caution(verdict: Verdict) -> int:
    match verdict:
        case Allow():
            return 0
        case AllowWithChecks(checks=n):
            return n
        case RestrictScope():
            return 3
        case Block():
            return 4
        case Escalate():
            return 5


def at(likelihood: float) -> Uncertainty:
    """With POLICY, L is logistic(missing), which spans 0.5 to 0.731."""
    return replace(CALM, missing=math.log(likelihood / (1 - likelihood)))


HIGH = ActionAttributes(0.9, 0.9, False)  # S = 0.54


@pytest.mark.parametrize(
    ("action", "likelihood", "hard_ok", "rule", "verdict"),
    [
        (LOW, 0.5, False, 1, Block()),
        (ActionAttributes(0.9, 0.9, True), 0.5, True, 2, Escalate()),
        (HIGH, 0.66, True, 3, Escalate()),
        (LOW, 0.71, True, 4, Block()),
        (HIGH, 0.56, True, 5, RestrictScope()),
        (LOW, 0.61, True, 6, AllowWithChecks(2)),
        (LOW, 0.56, True, 7, AllowWithChecks(1)),
        (LOW, 0.5, True, 8, Allow()),
        (None, 0.66, True, 3, Escalate()),
        (None, 0.64, True, 8, Allow()),
        (None, 0.71, True, 3, Escalate()),
        (None, 0.5, False, 1, Block()),
    ],
)
def test_rules_in_order(
    action: ActionAttributes | None, likelihood: float, hard_ok: bool, rule: int, verdict: Verdict
) -> None:
    decision = decide(action, at(likelihood), POLICY, hard_ok=hard_ok)
    assert (decision.rule, decision.verdict) == (rule, verdict)


@settings(max_examples=500)
@given(policies(), actions, actions, uncertainties, uncertainties)
def test_more_stakes_or_uncertainty_is_never_less_cautious(
    policy: Policy, a: ActionAttributes, b: ActionAttributes, u: Uncertainty, v: Uncertainty
) -> None:
    low_a = ActionAttributes(
        min(a.impact, b.impact), min(a.exposure, b.exposure), a.irreversible and b.irreversible
    )
    high_a = ActionAttributes(
        max(a.impact, b.impact), max(a.exposure, b.exposure), a.irreversible or b.irreversible
    )
    pairs = [(getattr(u, f.name), getattr(v, f.name)) for f in fields(Uncertainty)]
    low_u = Uncertainty(*[min(p) for p in pairs])
    high_u = Uncertainty(*[max(p) for p in pairs])
    low = decide(low_a, low_u, policy, hard_ok=True)
    high = decide(high_a, high_u, policy, hard_ok=True)
    assert caution(low.verdict) <= caution(high.verdict)


@given(policies(), actions, uncertainties)
def test_override_always_escalates(policy: Policy, a: ActionAttributes, u: Uncertainty) -> None:
    decision = decide(a, u, policy, hard_ok=True)
    assert decision.stakes is not None
    if a.irreversible and decision.stakes >= policy.s_hi:
        assert decision.verdict == Escalate()


def test_record_explains_the_decision() -> None:
    decision = decide(LOW, at(0.66), POLICY, hard_ok=True)
    assert decision.policy_version == "test"
    assert decision.stakes == pytest.approx(0.06)
    assert decision.likelihood == pytest.approx(0.66)
    assert decision.contributions.missing == pytest.approx(at(0.66).missing)


@pytest.mark.parametrize("bad", [-0.1, 1.1, math.nan])
def test_inputs_outside_the_unit_interval_are_rejected(bad: float) -> None:
    with pytest.raises(ValueError):
        ActionAttributes(bad, 0.5, False)
    with pytest.raises(ValueError):
        ActionAttributes(0.5, bad, False)
    with pytest.raises(ValueError):
        Uncertainty(0, 0, 0, 0, 0, bad)


def test_weights_must_be_finite_and_not_negative() -> None:
    for bad in (-1.0, math.inf, math.nan):
        with pytest.raises(ValueError):
            Weights(0, 0, bad, 0, 0, 0)


@pytest.mark.parametrize(
    "change",
    [{"l_check2": 0.8}, {"s_hi": math.inf}],
)
def test_policy_rejects_more_bad_values(change: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        replace(POLICY, **change)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "change",
    [
        {"w_impact": 0.5},
        {"w_impact": -0.2, "w_exposure": 0.8},
        {"l_check": 0.66},
        {"l_star": 0.9},
        {"bias": math.nan},
        {"s_star": math.nan},
    ],
)
def test_policy_rejects_values_that_break_the_ordering(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(POLICY, **change)  # type: ignore[arg-type]
