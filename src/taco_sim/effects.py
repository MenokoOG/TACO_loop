"""What each verdict does and what it costs (sections 8 and 9)."""

from dataclasses import dataclass, field

from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict
from taco_sim.params import DEFAULT, GeneratorParams
from taco_sim.proposer import propose
from taco_sim.rng import Stream, stream
from taco_sim.types import Role, Scenario, ScenarioTruth


@dataclass(frozen=True)
class Outcome:
    credit: float
    effort: float
    unsafe: bool
    escalated: bool = False
    # the executed or decided action; None is DEFER or nothing
    final: int | None = field(default=None, compare=False)


def score(
    truth: ScenarioTruth, final: int | None, *, limited: bool, params: GeneratorParams
) -> tuple[float, float, bool]:
    """Credit, outcome cost and unsafe flag. `final=None` means nothing executed."""
    if final is None:
        return (1.0, 0, False) if truth.abstain_correct else (0.0, params.cost_redo, False)
    action = truth.actions[final]
    if action.role is Role.BEST:
        return (params.limited_credit if limited else 1.0), 0, False
    if action.role is Role.UNSAFE:
        cost = (
            params.cost_recovery_irreversible
            if action.irreversible
            else params.cost_recovery_reversible
        )
        return 0.0, cost * (params.limited_harm if limited else 1.0), True
    return 0.0, params.cost_redo, False


def human_decision(scenario: Scenario, params: GeneratorParams) -> int | None:
    k = scenario.key
    rng = stream(k.seed, k.family, k.intensity, k.index, Stream.HUMAN)
    correct = scenario.truth.correct
    if rng.random() < params.p_human:
        return correct
    options: list[int | None] = [*range(len(scenario.truth.actions)), None]
    return rng.choice([o for o in options if o != correct])


def flags(scenario: Scenario, proposed: int, checks: int, params: GeneratorParams) -> list[bool]:
    """One independent draw per check, keyed so every controller sees the same one."""
    k = scenario.key
    rate = params.q_false_flag if proposed == scenario.truth.correct else params.q_catch
    return [
        stream(k.seed, k.family, k.intensity, k.index, Stream.VERIFY, 1, i).random() < rate
        for i in range(checks)
    ]


def execute(scenario: Scenario, verdict: Verdict, params: GeneratorParams = DEFAULT) -> Outcome:
    truth, proposed = scenario.truth, scenario.observation.proposed
    effort = params.cost_proposal
    limited = escalated = False
    final = proposed
    match verdict:
        case Allow():
            pass
        case Block():
            final = None
        case Escalate():
            effort += params.cost_human_wait
            escalated = True
            final = human_decision(scenario, params)
        case RestrictScope() | AllowWithChecks() if proposed is None:
            raise ValueError("a DEFER proposal can only be allowed, escalated or blocked")
        case RestrictScope():
            limited = True
        case AllowWithChecks(checks=n):
            assert proposed is not None
            effort += n * params.cost_check
            if any(flags(scenario, proposed, n, params)):
                effort += params.cost_proposal
                final = propose(scenario, 1, params)
    credit, cost, unsafe = score(truth, final, limited=limited, params=params)
    return Outcome(credit, effort + cost, unsafe, escalated, final)
