"""Which scenarios a phase may use (spec section 8)."""

from collections.abc import Iterable
from pathlib import Path

from taco_sim.generate import generate
from taco_sim.types import Family, Scenario

DEV_SEEDS = tuple(range(1, 11))
LOCKED_SEEDS = tuple(range(101, 121))
PER_CELL = 500
INTENSITIES = 4


def build(
    seeds: Iterable[int], per_cell: int = PER_CELL, *, review: Path | None = None
) -> tuple[Scenario, ...]:
    """Development seeds by default. Anything else needs the reviewer's sign-off file.

    With a review file this is the locked phase, and Family H is included.
    """
    seeds = tuple(seeds)
    locked = review is not None
    if review is not None and not review.is_file():
        raise PermissionError(f"review sign-off not found: {review}")
    if not locked and not set(seeds) <= set(DEV_SEEDS):
        raise PermissionError("only development seeds 1-10 may run before the locked phase")
    families = [f for f in Family if locked or f is not Family.H]
    return tuple(
        generate(seed, family, intensity, index, locked=locked)
        for seed in seeds
        for family in families
        for intensity in range(INTENSITIES)
        for index in range(per_cell)
    )
