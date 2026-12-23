"""Run one controller over many scenarios. Results are tallied per seed and cell."""

import csv
from collections.abc import Iterable, Mapping
from dataclasses import astuple, fields
from pathlib import Path

from taco_sim.controllers import Controller
from taco_sim.experiment.metrics import Tally, tally
from taco_sim.experiment.prepared import Prepared
from taco_sim.rng import Stream, stream
from taco_sim.types import Scenario

Cell = tuple[int, str, int]  # seed, family, intensity


def prepare(scenarios: Iterable[Scenario]) -> tuple[Prepared, ...]:
    out = []
    for s in scenarios:
        k = s.key
        draw = stream(k.seed, k.family, k.intensity, k.index, Stream.CONTROLLER).random()
        out.append(Prepared(s, draw))
    return tuple(out)


def run(controller: Controller, prepared: Iterable[Prepared]) -> dict[Cell, Tally]:
    cells: dict[Cell, Tally] = {}
    # Sorted, so floating-point sums do not depend on the order scenarios arrive in.
    ordered = sorted(prepared, key=lambda p: astuple(p.scenario.key))
    for p in ordered:
        key = p.scenario.key
        cell = (key.seed, str(key.family), key.intensity)
        verdict = controller(p.scenario.observation, p.draw)
        cells[cell] = cells.get(cell, Tally()) + tally(p, verdict)
    return cells


def write_csv(path: Path, results: Mapping[str, Mapping[Cell, Tally]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["controller", "seed", "family", "intensity", *(f.name for f in fields(Tally))]
        )
        for name, cells in results.items():
            for cell, result in sorted(cells.items()):
                writer.writerow([name, *cell, *astuple(result)])
