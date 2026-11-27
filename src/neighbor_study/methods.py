"""Distance kernels. Raw negative distances are deliberately preserved."""

from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np


def direct(queries, database):
    # One query at a time avoids an nq * nb * dimension temporary allocation.
    result = np.empty((len(queries), len(database)), dtype=queries.dtype)
    for i, query in enumerate(queries):
        delta = query - database
        result[i] = np.sum(delta * delta, axis=1, dtype=queries.dtype)
    return result


def expanded(queries, database):
    qnorm = np.sum(queries * queries, axis=1, dtype=queries.dtype)
    dnorm = np.sum(database * database, axis=1, dtype=database.dtype)
    return (qnorm[:, None] + dnorm[None, :]) - queries.dtype.type(2) * (queries @ database.T)


def _expanded_reduction(queries, database, dtype):
    qnorm = np.sum(queries * queries, axis=1, dtype=dtype)
    dnorm = np.sum(database * database, axis=1, dtype=dtype)
    result = np.empty((len(queries), len(database)), dtype=dtype)
    for i, query in enumerate(queries):
        dot = np.sum(query * database, axis=1, dtype=dtype)
        result[i] = (qnorm[i] + dnorm) - dtype(2) * dot
    return result


def expanded_explicit32(queries, database):
    """Matched per-query reduction control with float32 accumulation."""
    return _expanded_reduction(queries, database, np.float32)


def expanded_sum64(queries, database):
    """Multiply in the input dtype, then sum and subtract in float64.

    This deliberately differs from widening operands before multiplication.
    The per-query loop also differs from BLAS matmul, so this is an arithmetic
    isolation experiment rather than a fair speed comparison.
    """
    return _expanded_reduction(queries, database, np.float64)


def expanded_full64(queries, database):
    """Widen already stored values before products, sums, and subtraction."""
    return expanded(queries.astype(np.float64), database.astype(np.float64))


def expanded_full64_output32(queries, database):
    """Isolate final output rounding after widened intermediate evaluation."""
    return expanded_full64(queries, database).astype(np.float32)


@dataclass
class Method:
    name: str
    queries: np.ndarray
    database: np.ndarray
    kernel: object
    input_condition: str
    preparation_ns: int = 0

    def run(self):
        return self.kernel(self.queries, self.database)


def prepare_methods(ideal_queries, ideal_database, dtype, center):
    dtype = np.dtype(dtype)
    start = perf_counter_ns()
    queries, database = ideal_queries.astype(dtype), ideal_database.astype(dtype)
    conversion_ns = perf_counter_ns() - start
    methods = [Method("direct", queries, database, direct, "stored_original"),
               Method("expanded", queries, database, expanded, "stored_original")]
    start = perf_counter_ns()
    cq, cd = queries - dtype.type(center), database - dtype.type(center)
    methods.append(Method("center_after", cq, cd, expanded, "stored_original", perf_counter_ns() - start))
    start = perf_counter_ns()
    bq, bd = (ideal_queries - center).astype(dtype), (ideal_database - center).astype(dtype)
    methods.append(Method("center_before", bq, bd, expanded, "centered_before_storage", perf_counter_ns() - start))
    return methods, conversion_ns


def time_method(method, repeats):
    if repeats < 1:
        raise ValueError("At least one repeat is required")
    method.run()  # Warm-up outside all measurements.
    times = []
    result = None
    for _ in range(repeats):
        start = perf_counter_ns()
        result = method.run()
        times.append(perf_counter_ns() - start)
    return result, times
