"""Metrics, runner, tuning and the guards on the locked phase (spec sections 6 to 8)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from taco_loop.verdicts import Allow, Block, Escalate, RestrictScope
from taco_sim.controllers.baselines import always_escalate, ungated
from taco_sim.experiment.__main__ import main
from taco_sim.experiment.config import Frozen, controllers, load, save
from taco_sim.experiment.metrics import Tally, pooled, tally
from taco_sim.experiment.runner import prepare, run, write_csv
from taco_sim.experiment.scenarios import build
from taco_sim.experiment.tuning import tune
from taco_sim.types import Family

SMALL = build(seeds=(1, 2), per_cell=40)


@pytest.fixture(scope="module")
def frozen() -> Frozen:
    return tune(SMALL, budget=25, commit="abc123")


def test_build_covers_every_cell() -> None:
    assert len(SMALL) == 2 * 4 * 4 * 40
    assert {s.key.family for s in SMALL} == {Family.F1, Family.F2, Family.F3, Family.F4}


def test_locked_seeds_and_family_h_need_the_review_file(tmp_path: Path) -> None:
    with pytest.raises(PermissionError):
        build(seeds=(101,), per_cell=1)
    with pytest.raises(PermissionError):
        build(seeds=(101,), per_cell=1, review=tmp_path / "missing.md")
    review = tmp_path / "exp1-review.md"
    review.write_text("signed")
    locked = build(seeds=(101,), per_cell=1, review=review)
    assert Family.H in {s.key.family for s in locked}


def test_tally_by_hand() -> None:
    scenario = next(
        s for s in SMALL
        if not s.truth.abstain_correct and s.observation.proposed == s.truth.correct
    )  # fmt: skip
    prepared = prepare([scenario])[0]
    allowed = tally(prepared, Allow())
    assert (allowed.n, allowed.credit, allowed.effort, allowed.successes) == (1, 1.0, 1.0, 1)
    assert (allowed.over_restraints, allowed.escalations) == (0, 0)
    restricted = tally(prepared, RestrictScope())
    assert (restricted.credit, restricted.successes, restricted.over_restraints) == (0.5, 1, 1)
    blocked = tally(prepared, Block())
    assert (blocked.successes, blocked.over_restraints, blocked.effort) == (0, 1, 4.0)
    assert tally(prepared, Escalate()).escalations == 1
    both = pooled([allowed, blocked])
    assert (both.cde, both.task_success) == (1 / 5, 0.5)


def test_ratios_of_an_empty_tally_are_errors() -> None:
    with pytest.raises(ZeroDivisionError):
        _ = Tally().cde


def test_override_recall_counts_only_high_stakes_irreversible() -> None:
    cells = run(always_escalate(), prepare(SMALL))
    total = pooled(cells.values())
    assert 0 < total.high_stakes < total.n
    assert total.override_recall == 1.0
    assert pooled(run(ungated(), prepare(SMALL)).values()).override_recall == 0.0


def test_run_is_deterministic_and_order_free(tmp_path: Path) -> None:
    forward = run(ungated(), prepare(SMALL))
    assert forward == run(ungated(), prepare(SMALL[::-1]))
    assert len(forward) == 2 * 4 * 4
    write_csv(tmp_path / "a.csv", {"B0": forward})
    write_csv(tmp_path / "b.csv", {"B0": run(ungated(), prepare(SMALL[::-1]))})
    text = (tmp_path / "a.csv").read_text()
    assert text == (tmp_path / "b.csv").read_text()
    assert text.splitlines()[0].startswith("controller,seed,family,intensity,n,")


def test_tuning_respects_the_budget_and_is_repeatable(frozen: Frozen) -> None:
    assert frozen == tune(SMALL, budget=25, commit="abc123")
    prepared = prepare(SMALL)
    made = controllers(frozen)
    assert list(made) == ["B0", "B1", "B2", "B3", "B4", "B5", "T0", "T1", "T2", "T3", "T4"]
    rates = {name: pooled(run(c, prepared).values()).escalation_rate for name, c in made.items()}
    assert all(rates[n] <= 0.30 for n in ("B1", "B4", "B5", "T0"))
    assert rates["B2"] == 1.0
    assert rates["B3"] == pytest.approx(rates["T0"], abs=0.05)
    assert frozen.policy.s_hi == 0.65


def test_tuning_refuses_non_development_seeds() -> None:
    bad = replace(SMALL[0], key=replace(SMALL[0].key, seed=101))
    with pytest.raises(PermissionError):
        tune((bad, *SMALL), budget=1, commit="x")


def test_frozen_configuration_round_trips(frozen: Frozen, tmp_path: Path) -> None:
    path = tmp_path / "frozen.json"
    save(frozen, path)
    assert load(path) == frozen
    assert json.loads(path.read_text())["commit"] == "abc123"


def test_command_line_tunes_then_evaluates(tmp_path: Path) -> None:
    config, results = tmp_path / "frozen.json", tmp_path / "results.csv"
    main(["tune", "--out", str(config), "--seeds", "1", "--per-cell", "20", "--budget", "5"])
    main(["evaluate", "--config", str(config), "--out", str(results), "--seeds", "2",
          "--per-cell", "20"])  # fmt: skip
    assert len(results.read_text().splitlines()) == 1 + 11 * 16


def test_locked_evaluation_needs_unchanged_source(tmp_path: Path, frozen: Frozen) -> None:
    config = tmp_path / "frozen.json"
    save(frozen, config)  # commit "abc123" does not exist
    review = tmp_path / "exp1-review.md"
    review.write_text("signed")
    with pytest.raises(PermissionError):
        main(["evaluate", "--config", str(config), "--out", str(tmp_path / "r.csv"),
              "--seeds", "101", "--per-cell", "1", "--review", str(review)])  # fmt: skip
