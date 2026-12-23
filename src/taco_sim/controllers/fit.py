"""Weighted logistic regression by projected Newton steps, standard library only."""

import math
from collections.abc import Sequence

Vector = list[float]


def _loss(rows: list[Vector], y: Sequence[bool], w: Sequence[float], beta: Vector,
          ridge: float) -> float:  # fmt: skip
    total = 0.5 * ridge * sum(b * b for b in beta[1:])
    for x, label, weight in zip(rows, y, w, strict=True):
        z = sum(b * v for b, v in zip(beta, x, strict=True))
        # log(1 + exp(z)) - label * z, written so large z cannot overflow
        total += weight * (max(z, 0) + math.log1p(math.exp(-abs(z))) - label * z)
    return total


def _derivatives(rows: list[Vector], y: Sequence[bool], w: Sequence[float], beta: Vector,
                 ridge: float) -> tuple[Vector, list[Vector]]:  # fmt: skip
    n = len(beta)
    gradient = [0.0] + [ridge * b for b in beta[1:]]
    hessian = [[ridge if i == j and i else 0.0 for j in range(n)] for i in range(n)]
    for x, label, weight in zip(rows, y, w, strict=True):
        z = sum(b * v for b, v in zip(beta, x, strict=True))
        p = 1 / (1 + math.exp(-max(min(z, 35.0), -35.0)))
        error, curve = weight * (p - label), weight * p * (1 - p)
        for i, xi in enumerate(x):
            if xi:
                gradient[i] += error * xi
                row, scaled = hessian[i], curve * xi
                for j in range(i + 1):
                    row[j] += scaled * x[j]
    for i in range(n):
        for j in range(i):
            hessian[j][i] = hessian[i][j]
        hessian[i][i] += 1e-12  # keeps a feature that is always zero solvable
    return gradient, hessian


def _solve(matrix: list[Vector], vector: Vector) -> Vector:
    n = len(vector)
    a = [[*row, value] for row, value in zip(matrix, vector, strict=True)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(col + 1, n):
            factor = a[r][col] / a[col][col]
            for c in range(col, n + 1):
                a[r][c] -= factor * a[col][c]
    out = [0.0] * n
    for r in reversed(range(n)):
        out[r] = (a[r][n] - sum(a[r][c] * out[c] for c in range(r + 1, n))) / a[r][r]
    return out


def fit_logistic(
    features: Sequence[tuple[float, ...]],
    labels: Sequence[bool],
    *,
    weights: Sequence[float] | None = None,
    nonnegative: bool = False,
    ridge: float = 1e-6,
    max_steps: int = 50,
) -> tuple[float, tuple[float, ...]]:
    """Return the bias and weights. `nonnegative` constrains the weights, not the bias."""
    if len(set(labels)) != 2:
        raise ValueError("fitting needs examples of both classes")
    rows = [[1.0, *x] for x in features]
    w = weights if weights is not None else [1.0] * len(rows)
    beta = [0.0] * len(rows[0])
    loss = _loss(rows, labels, w, beta, ridge)
    for _ in range(max_steps):
        gradient, hessian = _derivatives(rows, labels, w, beta, ridge)
        # A weight resting on the bound and pushing outwards stays fixed this step.
        free = [i for i in range(len(beta))
                if not (nonnegative and i and beta[i] <= 0 and gradient[i] > 0)]  # fmt: skip
        step = _solve([[hessian[i][j] for j in free] for i in free], [gradient[i] for i in free])
        scale = 1.0
        while True:
            trial = list(beta)
            for i, delta in zip(free, step, strict=True):
                trial[i] -= scale * delta
                if nonnegative and i:
                    trial[i] = max(trial[i], 0.0)
            trial_loss = _loss(rows, labels, w, trial, ridge)
            if trial_loss <= loss or scale < 1e-8:
                break
            scale /= 2
        converged = max(abs(a - b) for a, b in zip(trial, beta, strict=True)) < 1e-8
        if trial_loss <= loss:
            beta, loss = trial, trial_loss
        if converged:
            return beta[0], tuple(beta[1:])
    raise RuntimeError(f"logistic fit did not converge in {max_steps} steps")
