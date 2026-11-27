from fractions import Fraction

import numpy as np

from neighbor_study.followup import from_archive
from neighbor_study.methods import expanded_explicit32, expanded_full64, expanded_full64_output32, expanded_sum64
from neighbor_study.reference import exact_squared_distances


def test_widening_operands_differs_from_only_widening_sums():
    # The float32 square of 4097 loses its low unit. Widening only the sum cannot
    # recover that unit, but widening before multiplication can.
    q = np.array([[4096.0]], dtype=np.float32)
    d = np.array([[4097.0]], dtype=np.float32)
    exact = exact_squared_distances(q, d).value(0, 0)
    assert exact == Fraction(1)
    assert expanded_explicit32(q, d)[0, 0] == 0
    assert expanded_sum64(q, d)[0, 0] == 0
    assert expanded_full64(q, d)[0, 0] == 1
    assert expanded_full64_output32(q, d)[0, 0] == 1


def test_wide_arithmetic_does_not_restore_input_storage_loss():
    q = np.array([[2 ** 30]], dtype=np.float32)
    d = np.array([[2 ** 30 + 1]], dtype=np.float32)
    assert exact_squared_distances(q, d).value(0, 0) == 0
    assert expanded_full64(q, d)[0, 0] == 0


def test_archive_roundtrip_preserves_large_exact_integers():
    q = np.array([[2 ** 30, 1 / 65536]], dtype=np.float64)
    d = np.array([[0.0, 0.0]], dtype=np.float64)
    ref = exact_squared_distances(q, d)
    loaded = from_archive(ref.archive("example"), "example")
    assert loaded.value(0, 0) == ref.value(0, 0)
    assert loaded.numerators[0, 0] > 2 ** 64
