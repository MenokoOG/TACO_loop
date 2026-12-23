"""Command line: `tune` writes a frozen configuration, `evaluate` runs it."""

import argparse
import subprocess
from collections.abc import Sequence
from pathlib import Path

from taco_sim.experiment.config import controllers, load, save
from taco_sim.experiment.metrics import pooled
from taco_sim.experiment.runner import prepare, run, write_csv
from taco_sim.experiment.scenarios import DEV_SEEDS, PER_CELL, build
from taco_sim.experiment.tuning import BUDGET, tune


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=30, check=False)


def _head() -> str:
    result = _git("rev-parse", "HEAD")
    if result.returncode != 0:
        raise RuntimeError(f"cannot read the commit hash: {result.stderr.strip()}")
    return result.stdout.strip()


def _require_unchanged_source(commit: str) -> None:
    """The locked run uses the code that was tuned, with nothing edited since."""
    changed = _git("diff", "--quiet", commit, "--", "src")
    untracked = _git("ls-files", "--others", "--exclude-standard", "--", "src")
    if changed.returncode != 0 or untracked.returncode != 0 or untracked.stdout:
        raise PermissionError(f"source differs from the frozen commit {commit}")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m taco_sim.experiment")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("tune", "evaluate"):
        sub = commands.add_parser(name)
        sub.add_argument("--out", type=Path, required=True)
        sub.add_argument("--seeds", type=int, nargs="+", default=list(DEV_SEEDS))
        sub.add_argument("--per-cell", type=int, default=PER_CELL)
    commands.choices["tune"].add_argument("--budget", type=int, default=BUDGET)
    commands.choices["evaluate"].add_argument("--config", type=Path, required=True)
    commands.choices["evaluate"].add_argument(
        "--review", type=Path, help="reviewer sign-off file; turns on the locked phase"
    )
    args = parser.parse_args(argv)

    if args.command == "tune":
        scenarios = build(args.seeds, args.per_cell)
        save(tune(scenarios, commit=_head(), budget=args.budget), args.out)
        return

    config = load(args.config)
    if args.review is not None:
        _require_unchanged_source(config.commit)
    prepared = prepare(build(args.seeds, args.per_cell, review=args.review))
    results = {name: run(c, prepared) for name, c in controllers(config).items()}
    write_csv(args.out, results)
    for name, cells in results.items():
        total = pooled(cells.values())
        print(
            f"{name}: cde={total.cde:.4f} unsafe={total.unsafe_rate:.3f} "
            f"escalation={total.escalation_rate:.3f} success={total.task_success:.3f}"
        )


if __name__ == "__main__":
    main()
