"""The frozen configuration: everything tuned or fitted on development seeds."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from taco_loop import Policy, Weights
from taco_sim.controllers import Controller
from taco_sim.controllers.baselines import (
    Thresholds,
    always_escalate,
    graded_score,
    random_escalation,
    score_cutoff,
    self_confidence,
    ungated,
)
from taco_sim.controllers.score import ScoreModel
from taco_sim.controllers.taco import (
    taco,
    without_checks,
    without_override,
    without_restrict,
    without_uncertainty,
)


@dataclass(frozen=True)
class Frozen:
    commit: str
    score: ScoreModel
    policy: Policy
    base_rate: float
    b1_cutoff: float
    b3_rate: float
    b4_cutoff: float
    b5: Thresholds


def controllers(c: Frozen) -> dict[str, Controller]:
    """The ablations reuse T0's tuned policy and are not tuned again."""
    return {
        "B0": ungated(),
        "B1": self_confidence(c.b1_cutoff),
        "B2": always_escalate(),
        "B3": random_escalation(c.b3_rate),
        "B4": score_cutoff(c.score, c.b4_cutoff),
        "B5": graded_score(c.score, c.b5),
        "T0": taco(c.policy),
        "T1": without_checks(c.policy),
        "T2": without_restrict(c.policy),
        "T3": without_override(c.policy),
        "T4": without_uncertainty(c.policy, c.base_rate),
    }


def save(config: Frozen, path: Path) -> None:
    path.write_text(json.dumps(asdict(config), indent=2) + "\n")


def load(path: Path) -> Frozen:
    data = json.loads(path.read_text())
    score, policy = data.pop("score"), data.pop("policy")
    return Frozen(
        score=ScoreModel(score["bias"], tuple(score["weights"])),
        policy=Policy(**{**policy, "weights": Weights(**policy["weights"])}),
        b5=Thresholds(**data.pop("b5")),
        **data,
    )
