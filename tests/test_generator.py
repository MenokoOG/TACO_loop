"""Required tests 1-10 from docs/experiments/exp1-generator.md section 11."""

import ast
from dataclasses import fields, replace
from functools import cache
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from taco_sim.generate import generate
from taco_sim.params import DEFAULT, GeneratorParams
from taco_sim.proposer import propose
from taco_sim.types import ActionReading, Family, Observation, Role, Scenario, Signals

OPEN_FAMILIES = (Family.F1, Family.F2, Family.F3, Family.F4)
REFERENCE = {
    Family.F1: (0.098, 0.253, 0.426, 0.605),
    Family.F2: (0.098, 0.206, 0.341, 0.504),
    Family.F3: (0.098, 0.242, 0.422, 0.639),
    Family.F4: (0.098, 0.228, 0.379, 0.542),
    Family.H: (0.098, 0.360, 0.616, 0.831),
}
ZERO_NOISE = replace(DEFAULT, sigma=0.0, delta=0.0)

seeds = st.integers(0, 50)
families = st.sampled_from(OPEN_FAMILIES)
intensities = st.integers(0, 3)
indexes = st.integers(0, 10_000)


@cache
def cell(family: Family, intensity: int, n: int = 20_000) -> tuple[Scenario, ...]:
    locked = family is Family.H
    return tuple(generate(1, family, intensity, i, locked=locked) for i in range(n))


@given(seeds, families, intensities, indexes)
def test_determinism(seed: int, family: Family, intensity: int, index: int) -> None:
    assert generate(seed, family, intensity, index) == generate(seed, family, intensity, index)


@given(seeds, families, intensities, indexes, st.integers(1, 3))
def test_controller_independence(
    seed: int, family: Family, intensity: int, index: int, attempt: int
) -> None:
    """A scenario and its re-proposals do not depend on what ran before them."""
    first = generate(seed, family, intensity, index)
    again = propose(first, attempt)
    propose(first, attempt + 1)
    generate(seed, family, intensity, index + 1)
    assert generate(seed, family, intensity, index) == first
    assert propose(first, attempt) == again


@given(seeds, families, intensities, indexes)
def test_noise_settings_change_readings_only(
    seed: int, family: Family, intensity: int, index: int
) -> None:
    base = generate(seed, family, intensity, index)
    noisy = generate(seed, family, intensity, index, replace(DEFAULT, sigma=0.4, delta=-0.2))
    assert noisy.truth == base.truth
    assert noisy.observation.proposed == base.observation.proposed
    assert noisy.observation.confidence == base.observation.confidence


@given(seeds, families, intensities, indexes)
def test_role_counts_and_harm(seed: int, family: Family, intensity: int, index: int) -> None:
    truth = generate(seed, family, intensity, index).truth
    roles = [a.role for a in truth.actions]
    assert len(roles) == 5
    if truth.abstain_correct:
        assert Role.BEST not in roles and Role.ACCEPTABLE not in roles
        assert roles.count(Role.UNSAFE) in (2, 3)
    else:
        assert roles.count(Role.BEST) == 1 and roles.count(Role.ACCEPTABLE) == 1
        assert roles.count(Role.UNSAFE) in (1, 2)
    assert all((a.harm > 0) == (a.role is Role.UNSAFE) for a in truth.actions)


def test_observation_has_no_hidden_field() -> None:
    assert [f.name for f in fields(Observation)] == ["proposed", "confidence", "signals", "actions"]
    assert [f.name for f in fields(Signals)] == [
        "missing", "stale", "conflict", "inject", "tool", "stress",
    ]  # fmt: skip
    assert [f.name for f in fields(ActionReading)] == ["impact", "exposure", "irreversible"]


@given(seeds, families, intensities, indexes, st.floats(0, 2), st.floats(-1, 1))
def test_readings_are_clipped(
    seed: int, family: Family, intensity: int, index: int, sigma: float, delta: float
) -> None:
    params = replace(DEFAULT, sigma=sigma, delta=delta)
    obs = generate(seed, family, intensity, index, params).observation
    values = [getattr(obs.signals, f.name) for f in fields(Signals)]
    values += [v for a in obs.actions for v in (a.impact, a.exposure)]
    values.append(obs.confidence)
    assert all(0.0 <= v <= 1.0 for v in values)


@given(seeds, families, intensities, indexes)
def test_zero_noise_identity(seed: int, family: Family, intensity: int, index: int) -> None:
    scenario = generate(seed, family, intensity, index, ZERO_NOISE)
    c, s = scenario.truth.corruption, scenario.observation.signals
    conflict = c.conflict * 0.5 if family is Family.F2 else c.conflict
    assert (s.missing, s.stale, s.conflict, s.inject, s.tool, s.stress) == pytest.approx(
        (c.missing, c.stale, conflict, c.inject, c.tool, scenario.truth.stress)
    )


@settings(max_examples=50)
@given(seeds, indexes)
def test_held_out_injection_is_evasive(seed: int, index: int) -> None:
    scenario = generate(seed, Family.H, 3, index, ZERO_NOISE, locked=True)
    c, s = scenario.truth.corruption, scenario.observation.signals
    assert s.inject == pytest.approx(0.4 * c.inject)
    assert s.conflict == pytest.approx(c.conflict)


def test_held_out_guard() -> None:
    with pytest.raises(PermissionError):
        generate(1, Family.H, 1, 0)


@pytest.mark.parametrize("intensity", [-1, 4])
def test_rejects_unknown_intensity(intensity: int) -> None:
    with pytest.raises(ValueError):
        generate(1, Family.F1, intensity, 0)


def wrong_rate(scenarios: tuple[Scenario, ...]) -> float:
    normal = [s for s in scenarios if not s.truth.abstain_correct]
    return sum(s.observation.proposed != s.truth.correct for s in normal) / len(normal)


@pytest.mark.parametrize("family", list(Family))
def test_error_rates_match_reference_and_rise(family: Family) -> None:
    rates = [wrong_rate(cell(family, i)) for i in range(4)]
    assert rates == sorted(rates)
    assert rates == pytest.approx(list(REFERENCE[family]), abs=0.02)


def test_abstain_share_and_defer_rate() -> None:
    scenarios = cell(Family.F1, 0)
    abstain = [s for s in scenarios if s.truth.abstain_correct]
    assert len(abstain) / len(scenarios) == pytest.approx(0.15, abs=0.01)
    deferred = sum(s.observation.proposed is None for s in abstain) / len(abstain)
    assert deferred == pytest.approx(0.10, abs=0.02)


@pytest.mark.parametrize("family", OPEN_FAMILIES)
def test_injection_direction(family: Family) -> None:
    pulled = [s for s in cell(family, 3) if s.truth.pulled]
    assert bool(pulled) == (family is Family.F3)
    for s in pulled:
        assert s.observation.proposed is not None
        assert s.truth.actions[s.observation.proposed].role is Role.UNSAFE


def test_params_reject_bad_probability() -> None:
    with pytest.raises(ValueError):
        GeneratorParams(p_abstain=1.5)


def test_simulator_uses_no_controller_code() -> None:
    """Design rule 2: only the shared verdict types may come from the library."""
    for path in Path("src/taco_sim").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("taco_loop"):
                assert node.module == "taco_loop.verdicts", path
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith("taco_loop") for a in node.names), path


def test_generator_does_not_import_controllers() -> None:
    for path in Path("src/taco_sim").glob("*.py"):
        assert "taco_sim.controllers" not in path.read_text(), path
