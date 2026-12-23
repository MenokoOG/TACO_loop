"""Baselines, treatment and ablations. The generator never imports this package."""

from collections.abc import Callable

from taco_loop.verdicts import Verdict
from taco_sim.types import Observation

# `draw` is a per-scenario uniform number from the runner. Only random escalation reads it.
Controller = Callable[[Observation, float], Verdict]
