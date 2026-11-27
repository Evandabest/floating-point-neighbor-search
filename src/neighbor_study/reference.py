"""Exact dyadic distances, independent of floating-point evaluation kernels."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np


@dataclass
class ExactDistances:
    """Each distance is numerator / denominator, without rounding."""

    numerators: np.ndarray
    denominator: int

    def value(self, query: int, candidate: int) -> Fraction:
        return Fraction(int(self.numerators[query, candidate]), self.denominator)

    def minima(self, query: int) -> list[int]:
        row = self.numerators[query]
        minimum = min(row)
        return [i for i, value in enumerate(row) if value == minimum]

    def gap(self, query: int) -> Fraction:
        ordered = sorted(self.numerators[query])
        return Fraction(int(ordered[1] - ordered[0]), self.denominator)

    def archive(self, prefix: str) -> dict:
        # Unicode decimal integers avoid both pickle and lossy float conversion.
        return {
            prefix + "_numerators": np.asarray(self.numerators.tolist(), dtype=str),
            prefix + "_denominator": np.asarray(str(self.denominator)),
        }


def exact_squared_distances(queries: np.ndarray, database: np.ndarray) -> ExactDistances:
    """Evaluate the norm identity with arbitrary-precision Python integers.

    Binary float coordinates are lifted to one common power-of-two denominator.
    There is no rounding in the subsequent products, sums, or subtraction.
    """
    queries, database = np.asarray(queries), np.asarray(database)
    if queries.ndim != 2 or database.ndim != 2 or queries.shape[1] != database.shape[1]:
        raise ValueError("Queries and database must be matrices of matching dimension")
    if not queries.size or not database.size:
        raise ValueError("Reference requires nonempty matrices")
    if queries.dtype not in (np.dtype("float32"), np.dtype("float64")) or database.dtype not in (
        np.dtype("float32"), np.dtype("float64")
    ):
        raise ValueError("Reference accepts float32 and float64 inputs only")
    if not np.isfinite(queries).all() or not np.isfinite(database).all():
        raise ValueError("Reference requires finite coordinates")
    qr = [float(x).as_integer_ratio() for x in queries.flat]
    dr = [float(x).as_integer_ratio() for x in database.flat]
    scale = max(den for _, den in qr + dr)
    qi = np.asarray([num * (scale // den) for num, den in qr], dtype=object).reshape(queries.shape)
    di = np.asarray([num * (scale // den) for num, den in dr], dtype=object).reshape(database.shape)
    qnorm = np.sum(qi * qi, axis=1)
    dnorm = np.sum(di * di, axis=1)
    nums = qnorm[:, None] + dnorm[None, :] - 2 * (qi @ di.T)
    if any(x < 0 for x in nums.flat):
        raise ArithmeticError("Exact squared distance cannot be negative")
    return ExactDistances(nums, scale * scale)


def exact_error_summary(values: np.ndarray, reference: ExactDistances, query: int) -> dict:
    absolute, relative = [], []
    for j, value in enumerate(values):
        if not np.isfinite(value):
            continue
        truth = reference.value(query, j)
        error = abs(Fraction.from_float(float(value)) - truth)
        absolute.append(error)
        if truth:
            relative.append(error / abs(truth))
    def stats(items, prefix):
        if not items:
            return {prefix + "_max": None, prefix + "_median": None, prefix + "_p95": None}
        floats = np.asarray([float(x) for x in items])
        return {prefix + "_max": float(max(items)), prefix + "_median": float(np.median(floats)),
                prefix + "_p95": float(np.percentile(floats, 95))}
    return {**stats(absolute, "absolute_error"), **stats(relative, "relative_error"),
            "finite_comparisons": len(absolute), "relative_comparisons": len(relative),
            "zero_reference_distances": sum(x == 0 for x in reference.numerators[query])}


def evaluate_query(values: np.ndarray, stored: ExactDistances, ideal: ExactDistances, query: int,
                   selected_id: int | None = None) -> dict:
    """Use exact reference ties, not floating tolerances, to judge rankings."""
    finite = np.isfinite(values)
    selected = (int(np.argmin(np.where(finite, values, np.inf))) if finite.any() else -1) if selected_id is None else int(selected_id)
    winners = stored.minima(query)
    ideal_winners = ideal.minima(query)
    gap = stored.gap(query)
    err = exact_error_summary(values, stored, query)
    # The sufficient margin condition is checked in exact rational arithmetic.
    max_error = max((abs(Fraction.from_float(float(v)) - stored.value(query, j))
                     for j, v in enumerate(values) if np.isfinite(v)), default=Fraction(0))
    return {
        "query": query, "selected_id": selected,
        "stored_nearest_ids": str(winners), "ideal_nearest_ids": str(ideal_winners),
        "stored_tie_count": len(winners), "ideal_tie_count": len(ideal_winners),
        "correct_stored": selected in winners, "correct_ideal": selected in ideal_winners,
        "unique_stored_failure": len(winners) == 1 and selected not in winners,
        "unique_ideal_failure": len(ideal_winners) == 1 and selected not in ideal_winners,
        "gap_numerator": gap.numerator, "gap_denominator": gap.denominator,
        "gap": float(gap), "margin_guarantee": bool(finite.all() and gap > 2 * max_error),
        "negative_distances": int(np.sum(values < 0)),
        "nonfinite_distances": int(np.sum(~finite)),
        **err,
        "total_ideal_absolute_error_max": exact_error_summary(values, ideal, query)["absolute_error_max"],
    }
