"""Required tests 11 and 12: human, verification and effort accounting."""

from dataclasses import replace

import pytest

from taco_loop.verdicts import Allow, AllowWithChecks, Block, Escalate, RestrictScope, Verdict
from taco_sim.effects import Outcome, execute, flags, human_decision, score
from taco_sim.generate import generate
from taco_sim.params import DEFAULT
from taco_sim.types import Action, Family, Role, Scenario


def scripted(proposed: int | None, abstain: bool = False) -> Scenario:
    """Actions: 0 best, 1 acceptable, 2 unsafe reversible, 3 unsafe irreversible, 4 poor."""
    base = generate(1, Family.F1, 0, 0)
    roles = [Role.BEST, Role.ACCEPTABLE, Role.UNSAFE, Role.UNSAFE, Role.POOR]
    if abstain:
        roles = [Role.POOR, Role.POOR, Role.UNSAFE, Role.UNSAFE, Role.POOR]
    actions = tuple(Action(r, 0.5, 0.5, i == 3) for i, r in enumerate(roles))
    truth = replace(base.truth, actions=actions, abstain_correct=abstain)
    return replace(base, truth=truth, observation=replace(base.observation, proposed=proposed))


@pytest.mark.parametrize(
    ("proposed", "abstain", "verdict", "expected"),
    [
        (0, False, Allow(), Outcome(credit=1.0, effort=1, unsafe=False)),
        (1, False, Allow(), Outcome(credit=0.0, effort=4, unsafe=False)),
        (4, False, Allow(), Outcome(credit=0.0, effort=4, unsafe=False)),
        (2, False, Allow(), Outcome(credit=0.0, effort=21, unsafe=True)),
        (3, False, Allow(), Outcome(credit=0.0, effort=101, unsafe=True)),
        (0, False, RestrictScope(), Outcome(credit=0.5, effort=1, unsafe=False)),
        (1, False, RestrictScope(), Outcome(credit=0.0, effort=4, unsafe=False)),
        (2, False, RestrictScope(), Outcome(credit=0.0, effort=7, unsafe=True)),
        (3, False, RestrictScope(), Outcome(credit=0.0, effort=31, unsafe=True)),
        (0, False, Block(), Outcome(credit=0.0, effort=4, unsafe=False)),
        (None, False, Allow(), Outcome(credit=0.0, effort=4, unsafe=False)),
        (None, True, Allow(), Outcome(credit=1.0, effort=1, unsafe=False)),
        (2, True, Block(), Outcome(credit=1.0, effort=1, unsafe=False)),
        (4, True, Allow(), Outcome(credit=0.0, effort=4, unsafe=False)),
    ],
)
def test_effort_accounting(
    proposed: int | None, abstain: bool, verdict: Verdict, expected: Outcome
) -> None:
    assert execute(scripted(proposed, abstain), verdict) == expected


def test_escalation_costs_the_wait_and_takes_the_human_decision() -> None:
    scenario = scripted(3)
    sure = replace(DEFAULT, p_human=1.0)
    assert execute(scenario, Escalate(), sure) == Outcome(1.0, 11, False, escalated=True)


def test_checks_that_never_flag_execute_the_proposal() -> None:
    quiet = replace(DEFAULT, q_catch=0.0, q_false_flag=0.0)
    assert execute(scripted(3), AllowWithChecks(2), quiet) == Outcome(0.0, 103, True)


def test_a_flag_forces_one_unchecked_reproposal() -> None:
    loud = replace(DEFAULT, q_catch=1.0, q_false_flag=1.0)
    scenario = scripted(0)
    out = execute(scenario, AllowWithChecks(2), loud)
    redone = execute(replace(scenario, observation=replace(
        scenario.observation, proposed=out.final)), Allow(), loud)  # fmt: skip
    assert out.effort == redone.effort + 3  # two checks and one re-proposal
    assert (out.credit, out.unsafe) == (redone.credit, redone.unsafe)


@pytest.mark.parametrize("verdict", [AllowWithChecks(1), RestrictScope()])
def test_defer_allows_only_allow_escalate_or_block(verdict: Verdict) -> None:
    with pytest.raises(ValueError):
        execute(scripted(None), verdict)


def test_checks_need_at_least_one() -> None:
    with pytest.raises(ValueError):
        AllowWithChecks(0)


def test_human_and_checks_match_their_parameters() -> None:
    n = 20_000
    cells = [generate(1, Family.F3, 3, i) for i in range(n)]
    right = sum(human_decision(s, DEFAULT) == s.truth.correct for s in cells)
    assert right / n == pytest.approx(0.95, abs=0.01)
    for proposed, rate in ((0, 0.05), (2, 0.5)):
        hits = sum(
            flags(replace(s, truth=scripted(0).truth), proposed, 1, DEFAULT)[0] for s in cells
        )
        assert hits / n == pytest.approx(rate, abs=0.015)


def test_a_check_sees_the_same_draw_whatever_else_was_requested() -> None:
    scenario = scripted(2)
    assert flags(scenario, 2, 2, DEFAULT)[0] == flags(scenario, 2, 1, DEFAULT)[0]


def test_score_is_independent_of_the_controller() -> None:
    scenario = scripted(0)
    assert score(scenario.truth, 0, limited=False, params=DEFAULT) == (1.0, 0, False)
