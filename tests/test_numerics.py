from fractions import Fraction

import numpy as np
import pytest

from neighbor_study.datasets import Case, make_dataset
from neighbor_study.methods import direct, expanded, prepare_methods
from neighbor_study.reference import exact_squared_distances, evaluate_query


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_integer_reference_matches_independent_fraction_subtractions(dtype):
    q = np.array([[0, -0.125, 1.5], [2 ** 20, 0.75, -3]], dtype=dtype)
    d = np.array([[1.25, 0, -2.5], [2 ** 20 + 0.5, 1, 0]], dtype=dtype)
    ref = exact_squared_distances(q, d)
    for i in range(len(q)):
        for j in range(len(d)):
            expected = sum((Fraction(float(a)) - Fraction(float(b))) ** 2 for a, b in zip(q[i], d[j]))
            assert ref.value(i, j) == expected


def test_cancellation_changes_ranking_and_centering_recovers_it():
    # The farther candidate is first: a spurious computed tie picks the wrong ID.
    q = np.full((1, 64), 2 ** 16, dtype=np.float32)
    d = np.repeat(q, 2, axis=0)
    d[0, 0] += 2
    d[1, 0] += 1
    ref = exact_squared_distances(q, d)
    np.testing.assert_array_equal(direct(q, d), [[4, 1]])
    assert evaluate_query(expanded(q, d)[0], ref, ref, 0)["unique_stored_failure"]
    np.testing.assert_array_equal(expanded(q - 2 ** 16, d - 2 ** 16), [[4, 1]])


def test_storage_loss_and_centering_order_are_different_experiments():
    q = np.array([[2 ** 30]], dtype=np.float64)
    d = np.array([[2 ** 30 + 2], [2 ** 30 + 1]], dtype=np.float64)
    ideal = exact_squared_distances(q, d)
    methods, _ = prepare_methods(q, d, "float32", 2 ** 30)
    stored = exact_squared_distances(methods[0].queries, methods[0].database)
    assert stored.minima(0) == [0, 1]
    assert ideal.minima(0) == [1]
    after = evaluate_query(methods[2].run()[0], stored, ideal, 0)
    assert after["correct_stored"] and not after["correct_ideal"]
    assert methods[3].run().tolist() == [[4, 1]]


def test_exact_ties_and_zero_reference_are_not_false_failures():
    q = np.array([[0.0]])
    d = np.array([[0.0], [0.0], [1.0]])
    ref = exact_squared_distances(q, d)
    row = evaluate_query(np.array([0, 0, 1.0]), ref, ref, 0)
    assert row["stored_tie_count"] == 2
    assert not row["unique_stored_failure"]
    assert row["relative_comparisons"] == 1
    assert row["zero_reference_distances"] == 2
    assert not row["margin_guarantee"]


def test_nonfinite_outputs_do_not_create_a_margin_guarantee():
    q, d = np.array([[0.0]]), np.array([[1.0], [2.0]])
    ref = exact_squared_distances(q, d)
    row = evaluate_query(np.array([np.nan, np.inf]), ref, ref, 0)
    assert row["selected_id"] == -1
    assert row["nonfinite_distances"] == 2
    assert not row["margin_guarantee"]


def test_dataset_translation_preserves_ideal_geometry():
    q, d = make_dataset(Case("ordinary", 4, 7), 20, 3)
    oq, od = make_dataset(Case("offset", 4, 7, 30), 20, 3)
    a, b = exact_squared_distances(q, d), exact_squared_distances(oq, od)
    for i in range(3):
        assert len(a.minima(i)) == 1
        for j in range(20):
            assert a.value(i, j) == b.value(i, j)


def test_margin_condition_implies_correct_unique_neighbor():
    q, d = np.array([[0.0]]), np.array([[1.0], [3.0]])
    ref = exact_squared_distances(q, d)
    row = evaluate_query(np.array([1.1, 8.9]), ref, ref, 0)
    assert row["margin_guarantee"] and row["correct_stored"]
