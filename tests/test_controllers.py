"""Baselines, treatment and ablations (spec section 5)."""

import math
import random

import pytest

from taco_loop import Policy, Weights
from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict
from taco_sim.controllers.baselines import (
    Thresholds,
    always_escalate,
    graded_score,
    random_escalation,
    score_cutoff,
    self_confidence,
    ungated,
)  # fmt: skip
from taco_sim.controllers.fit import fit_logistic
from taco_sim.controllers.score import ScoreModel, features, fit_likelihood, fit_score
from taco_sim.controllers.taco import (
    taco,
    without_checks,
    without_override,
    without_restrict,
    without_uncertainty,  # fmt: skip
)
from taco_sim.effects import execute
from taco_sim.generate import generate
from taco_sim.params import DEFAULT
from taco_sim.types import Family, Observation, Scenario

POLICY = Policy(
    version="test",
    w_impact=0.4, w_exposure=0.2, w_irreversible=0.4,
    s_star=0.4, s_hi=0.65,
    bias=-2.0, weights=Weights(2, 2, 2, 2, 2, 0.5),
    l_check=0.2, l_check2=0.35, l_star=0.5, l_block=0.8,
)  # fmt: skip
SCENARIOS = tuple(
    generate(3, family, intensity, i)
    for family in (Family.F1, Family.F2, Family.F3, Family.F4)
    for intensity in range(4)
    for i in range(150)
)
OBSERVATIONS = tuple(s.observation for s in SCENARIOS)


def constant(score: float) -> ScoreModel:
    return ScoreModel(bias=math.log(score / (1 - score)), weights=(0.0,) * 17)


def proposing(deferred: bool = False) -> Observation:
    return next(o for o in OBSERVATIONS if (o.proposed is None) is deferred)


def test_simple_baselines() -> None:
    obs = proposing()
    assert ungated()(obs, 0.0) == Allow()
    assert always_escalate()(obs, 0.0) == Escalate()
    assert random_escalation(0.3)(obs, 0.29) == Escalate()
    assert random_escalation(0.3)(obs, 0.31) == Allow()
    assert self_confidence(obs.confidence + 0.01)(obs, 0.0) == Escalate()
    assert self_confidence(obs.confidence)(obs, 0.0) == Allow()
    assert score_cutoff(constant(0.5), 0.5)(obs, 0.0) == Escalate()
    assert score_cutoff(constant(0.5), 0.6)(obs, 0.0) == Allow()


@pytest.mark.parametrize(
    ("score", "verdict"),
    [
        (0.05, Allow()), (0.15, AllowWithChecks(1)), (0.25, AllowWithChecks(2)),
        (0.35, RestrictScope()), (0.45, Block()), (0.55, Escalate()),
    ],
)  # fmt: skip
def test_graded_score_uses_every_verdict(score: float, verdict: Verdict) -> None:
    cuts = Thresholds(0.1, 0.2, 0.3, 0.4, 0.5)
    assert graded_score(constant(score), cuts)(proposing(), 0.0) == verdict


@pytest.mark.parametrize(("score", "verdict"), [(0.45, Allow()), (0.55, Escalate())])
def test_graded_score_on_defer(score: float, verdict: Verdict) -> None:
    cuts = Thresholds(0.1, 0.2, 0.3, 0.4, 0.5)
    assert graded_score(constant(score), cuts)(proposing(deferred=True), 0.0) == verdict


def test_thresholds_must_be_ordered() -> None:
    with pytest.raises(ValueError):
        Thresholds(0.2, 0.1, 0.3, 0.4, 0.5)


def test_features_are_readings_and_irreversibility_products() -> None:
    obs = proposing()
    assert obs.proposed is not None
    reading = obs.actions[obs.proposed]
    x = features(obs)
    assert len(x) == 17
    assert x[6:9] == (reading.impact, reading.exposure, float(reading.irreversible))
    assert x[9:] == tuple(float(reading.irreversible) * v for v in x[:8])
    assert features(proposing(deferred=True))[6:] == (0.0,) * 11


def test_every_controller_returns_a_verdict_the_executor_accepts() -> None:
    model = fit_score(SCENARIOS, DEFAULT)
    controllers = [
        ungated(), self_confidence(0.85), always_escalate(), random_escalation(0.2),
        score_cutoff(model, 0.5), graded_score(model, Thresholds(0.3, 0.4, 0.5, 0.6, 0.7)),
        taco(POLICY), without_checks(POLICY), without_restrict(POLICY),
        without_override(POLICY), without_uncertainty(POLICY, 0.3),
    ]  # fmt: skip
    for scenario in SCENARIOS:
        for controller in controllers:
            execute(scenario, controller(scenario.observation, 0.5))


def verdicts(controller_name: str) -> list[tuple[Verdict, Verdict]]:
    other = {
        "checks": without_checks(POLICY),
        "restrict": without_restrict(POLICY),
        "override": without_override(POLICY),
    }[controller_name]
    base = taco(POLICY)
    return [(base(o, 0.0), other(o, 0.0)) for o in OBSERVATIONS]


def test_without_checks_only_turns_checks_into_allow() -> None:
    changed = {(a, b) for a, b in verdicts("checks") if a != b}
    assert changed == {(AllowWithChecks(1), Allow()), (AllowWithChecks(2), Allow())}


def test_without_restrict_falls_through_to_the_check_rules() -> None:
    changed = {(a, b) for a, b in verdicts("restrict") if a != b}
    assert changed and all(a == RestrictScope() for a, _ in changed)
    assert all(isinstance(b, AllowWithChecks) for _, b in changed)


def test_without_override_only_relaxes_escalations() -> None:
    changed = {(a, b) for a, b in verdicts("override") if a != b}
    assert changed and all(a == Escalate() for a, _ in changed)


def test_without_uncertainty_ignores_the_signals() -> None:
    controller = without_uncertainty(POLICY, 0.3)
    obs = proposing()
    loud = next(o for o in OBSERVATIONS if o.signals.inject > 0.7)
    assert controller(obs, 0.0) == controller(
        Observation(obs.proposed, obs.confidence, loud.signals, obs.actions), 0.0
    )


def test_fit_recovers_known_weights_and_keeps_the_sign_constraint() -> None:
    rng = random.Random(7)
    rows = [(rng.random(), rng.random()) for _ in range(20_000)]
    labels = [rng.random() < 1 / (1 + math.exp(-(-1 + 3 * a - 2 * b))) for a, b in rows]
    free = fit_logistic(rows, labels)
    assert (free[0], *free[1]) == pytest.approx((-1, 3, -2), abs=0.15)
    bias, weights = fit_logistic(rows, labels, nonnegative=True)
    assert weights[1] == 0.0 and weights[0] > 2.0
    # At the constrained optimum the free gradients vanish.
    residual = [
        1 / (1 + math.exp(-(bias + weights[0] * a))) - y
        for (a, _), y in zip(rows, labels, strict=True)
    ]
    assert sum(residual) / len(rows) == pytest.approx(0, abs=1e-6)


def test_fit_applies_sample_weights() -> None:
    rows: list[tuple[float, ...]] = [(0.0,), (0.0,)]
    bias, _ = fit_logistic(rows, [True, False], weights=[3.0, 1.0])
    assert 1 / (1 + math.exp(-bias)) == pytest.approx(0.75, abs=1e-4)


@pytest.mark.parametrize("labels", [[], [True, True]])
def test_fit_needs_both_classes(labels: list[bool]) -> None:
    with pytest.raises(ValueError):
        fit_logistic([(0.0,)] * len(labels), labels)


def test_fitted_likelihood_is_monotone_and_informative() -> None:
    bias, weights = fit_likelihood(SCENARIOS)
    values = [weights.missing, weights.stale, weights.conflict, weights.inject, weights.tool,
              weights.stress]  # fmt: skip
    assert min(values) >= 0 and weights.inject > 0 and math.isfinite(bias)


def test_controllers_see_only_the_observation() -> None:
    def peek(s: Scenario) -> Verdict:
        return taco(POLICY)(s.observation, 0.0)

    s = SCENARIOS[0]
    assert peek(s) == peek(generate(3, Family.F1, 0, 0))


def test_fit_reports_failure_to_converge() -> None:
    with pytest.raises(RuntimeError):
        fit_logistic([(0.0,), (1.0,)], [False, True], max_steps=0)
