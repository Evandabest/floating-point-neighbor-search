"""Small, exactly representable synthetic datasets with planted close neighbors."""

from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class Case:
    family: str
    dimension: int
    seed: int
    offset_exponent: int | None = None
    gap_exponent: int = 0

    @property
    def offset(self):
        return 0.0 if self.offset_exponent is None else float(2 ** self.offset_exponent)

    @property
    def name(self):
        return f"{self.family}_d{self.dimension}_seed{self.seed}_a{self.offset_exponent}_g{self.gap_exponent}"

    def metadata(self):
        return {**asdict(self), "case": self.name, "offset": self.offset,
                "intended_gap_in_coordinate": 2.0 ** self.gap_exponent}


def make_dataset(case: Case, n_database: int, n_queries: int):
    if case.dimension < 1 or n_queries < 1 or n_database < 2 * n_queries:
        raise ValueError("Need positive dimension/query count and at least two database rows per query")
    if not -16 <= case.gap_exponent <= 0:
        raise ValueError("Gap exponent must be between -16 and 0")
    if case.offset_exponent is not None and not 0 <= case.offset_exponent <= 30:
        raise ValueError("Offset exponent must be between 0 and 30")
    rng = np.random.default_rng(case.seed)
    scale = 2 ** 16
    # Coordinates are multiples of 1/16. The small extra gap uses a finer grid.
    queries = rng.integers(-128, 129, size=(n_queries, case.dimension), dtype=np.int64) * (scale // 16)
    database = rng.integers(-128, 129, size=(n_database, case.dimension), dtype=np.int64) * (scale // 16)
    for i in range(n_queries):
        database[2 * i] = queries[i]
        database[2 * i + 1] = queries[i]
        database[2 * i, 0] += scale
        database[2 * i + 1, 0] += scale + 2 ** (16 + case.gap_exponent)
    database = database[rng.permutation(n_database)]
    offset_units = int(case.offset) * scale
    database, queries = database + offset_units, queries + offset_units
    # Integers here are <= 2**47, so float64 holds every ideal coordinate exactly.
    return queries.astype(np.float64) / scale, database.astype(np.float64) / scale


def cases(dimensions, seeds):
    for dimension in dimensions:
        for seed in seeds:
            yield Case("ordinary", dimension, seed)
            for exponent in (8, 12, 16, 20, 24, 28, 30):
                yield Case("offset", dimension, seed, exponent)
            for exponent in (8, 12):
                for gap in (-4, -8, -12):
                    yield Case("ranking_gap", dimension, seed, exponent, gap)
            for exponent in (24, 30):
                yield Case("input_resolution", dimension, seed, exponent, -8)
