"""A scenario with its controller draw and cached outcomes."""

from dataclasses import dataclass, field

from taco_loop.verdicts import Verdict
from taco_sim.effects import Outcome, execute
from taco_sim.types import Scenario


@dataclass(frozen=True)
class Prepared:
    scenario: Scenario
    draw: float
    # A verdict's outcome never depends on who asked, so tuning computes each one once.
    cache: dict[Verdict, Outcome] = field(default_factory=dict, compare=False)

    def outcome(self, verdict: Verdict) -> Outcome:
        if verdict not in self.cache:
            self.cache[verdict] = execute(self.scenario, verdict)
        return self.cache[verdict]
