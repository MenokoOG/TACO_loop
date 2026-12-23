"""Fit and search on development seeds only (spec sections 5 and 7)."""

from collections.abc import Callable, Sequence
from dataclasses import astuple, replace
from random import Random

from taco_loop import Policy, Uncertainty, decide
from taco_sim.controllers import Controller
from taco_sim.controllers.baselines import Thresholds, graded_score, score_cutoff, self_confidence
from taco_sim.controllers.score import features, fit_likelihood, fit_score
from taco_sim.controllers.taco import taco
from taco_sim.experiment.config import Frozen
from taco_sim.experiment.metrics import Tally, pooled
from taco_sim.experiment.prepared import Prepared
from taco_sim.experiment.runner import prepare, run
from taco_sim.experiment.scenarios import DEV_SEEDS
from taco_sim.params import DEFAULT
from taco_sim.types import Scenario

BUDGET = 200
ESCALATION_BUDGET = 0.30
SEARCH_SEED = "exp1-search"
W_IMPACT, W_EXPOSURE, W_IRREVERSIBLE, S_HI = 0.4, 0.2, 0.4, 0.65  # fixed, spec section 5


def quantile(ordered: Sequence[float], u: float) -> float:
    """The value a fraction `u` of the development readings fall below.

    Cut points are drawn this way for every controller, because the fitted scores bunch
    in different places and a uniform draw over (0, 1) would search them unequally.
    """
    return ordered[min(int(u * len(ordered)), len(ordered) - 1)]


def search[T](
    name: str,
    sample: Callable[[Random], T],
    build: Callable[[T], Controller],
    prepared: Sequence[Prepared],
    budget: int,
) -> tuple[T, Tally]:
    """Random search for the best CDE among configurations within the escalation budget."""
    rng = Random(f"{SEARCH_SEED}:{name}")
    best: tuple[T, Tally] | None = None
    for _ in range(budget):
        candidate = sample(rng)
        result = pooled(run(build(candidate), prepared).values())
        eligible = result.escalation_rate <= ESCALATION_BUDGET
        if eligible and (best is None or result.cde > best[1].cde):
            best = candidate, result
    if best is None:
        raise RuntimeError(f"{name}: no configuration within the escalation budget")
    return best


def tune(scenarios: Sequence[Scenario], *, commit: str, budget: int = BUDGET) -> Frozen:
    if not {s.key.seed for s in scenarios} <= set(DEV_SEEDS):
        raise PermissionError("tuning uses development seeds only")
    prepared = prepare(scenarios)
    score = fit_score(scenarios, DEFAULT)
    bias, weights = fit_likelihood(scenarios)
    wrong = sum(s.observation.proposed != s.truth.correct for s in scenarios)

    template = Policy(
        version="exp1-dev",
        w_impact=W_IMPACT,
        w_exposure=W_EXPOSURE,
        w_irreversible=W_IRREVERSIBLE,
        s_star=0.0,
        s_hi=S_HI,
        bias=bias,
        weights=weights,
        l_check=0.0,
        l_check2=0.0,
        l_star=0.0,
        l_block=1.0,
    )
    observations = [s.observation for s in scenarios]
    confidences = sorted(o.confidence for o in observations)
    scores = sorted(score.score(features(o)) for o in observations)
    likelihoods = sorted(
        decide(None, Uncertainty(*astuple(o.signals)), template, hard_ok=True).likelihood
        for o in observations
    )

    def policy(rng: Random) -> Policy:
        low, mid, high = sorted(rng.random() for _ in range(3))
        l_check, l_check2, l_block = (quantile(likelihoods, u) for u in (low, mid, high))
        return replace(
            template,
            s_star=rng.random(),
            l_check=l_check,
            l_check2=l_check2,
            l_star=quantile(likelihoods, rng.uniform(low, high)),
            l_block=l_block,
        )

    def thresholds(rng: Random) -> Thresholds:
        return Thresholds(*(quantile(scores, u) for u in sorted(rng.random() for _ in range(5))))

    def confidence_cutoff(rng: Random) -> float:
        return quantile(confidences, rng.random())

    def score_threshold(rng: Random) -> float:
        return quantile(scores, rng.random())

    b1, _ = search("B1", confidence_cutoff, self_confidence, prepared, budget)
    b4, _ = search("B4", score_threshold, lambda t: score_cutoff(score, t), prepared, budget)
    b5, _ = search("B5", thresholds, lambda t: graded_score(score, t), prepared, budget)
    t0, t0_result = search("T0", policy, taco, prepared, budget)
    return Frozen(
        commit=commit,
        score=score,
        policy=t0,
        base_rate=wrong / len(scenarios),
        b1_cutoff=b1,
        b3_rate=t0_result.escalation_rate,  # matched to the treatment
        b4_cutoff=b4,
        b5=b5,
    )
