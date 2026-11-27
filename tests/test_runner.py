import csv
import json

import numpy as np
import pytest

from neighbor_study.faiss_checks import float_search, hamming_check
from neighbor_study.reference import evaluate_query, exact_squared_distances
from neighbor_study.runner import run


def test_runner_exports_auditable_arrays_without_pickle(tmp_path):
    path = tmp_path / "run"
    summary = run(path, dimensions=[4], seeds=[11], n_database=12, n_queries=2,
                  repeats=2, use_faiss=False, max_cases=2)
    assert len(summary["distance_groups"]) == 8
    metadata = json.loads((path / "metadata.json").read_text())
    assert metadata["status"] == "complete"
    assert metadata["completed_cases"] == 2
    with (path / "measurements.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2 * 2 * 4 * 2  # cases, dtypes, methods, queries
    with np.load(next((path / "cases").glob("*.npz")), allow_pickle=False) as archive:
        assert "float32_stored_numerators" in archive.files
        assert archive["float32_stored_numerators"].dtype.kind == "U"
        assert archive["ideal_queries"].shape == (2, 4)
    with pytest.raises(FileExistsError):
        run(path, use_faiss=False)


def test_failed_run_keeps_its_status(tmp_path):
    path = tmp_path / "bad"
    with pytest.raises(ValueError, match="No cases"):
        run(path, families=["nonexistent"], use_faiss=False)
    assert json.loads((path / "metadata.json").read_text())["status"] == "failed"


def test_faiss_selection_respects_its_returned_id_for_ties():
    q = np.array([[0.0]])
    d = np.array([[1.0], [1.0]])
    reference = exact_squared_distances(q, d)
    row = evaluate_query(np.array([1.0, 1.0]), reference, reference, 0, selected_id=1)
    assert row["selected_id"] == 1 and row["correct_stored"]


def test_faiss_cpu_exact_small_examples_and_global_settings_are_restored():
    faiss = pytest.importorskip("faiss")
    old = (faiss.omp_get_max_threads(), faiss.cvar.distance_compute_blas_threshold)
    q = np.array([[0, 0], [1, 1]], dtype=np.float32)
    d = np.array([[0, 0], [2, 2], [3, 4]], dtype=np.float32)
    matrix, selected, times = float_search(faiss, q, d, 1, 2)
    np.testing.assert_array_equal(matrix, [[0, 8, 25], [2, 2, 13]])
    assert selected[0] == 0
    assert len(times) == 2
    assert old == (faiss.omp_get_max_threads(), faiss.cvar.distance_compute_blas_threshold)
    rows, arrays, times = hamming_check(faiss, 64, 7, 12, 2, 2)
    assert all(r["exact_distance_agreement"] and r["correct_nearest"] for r in rows)
    assert rows[0]["tie_count"] == 2
    assert arrays["reference"][0, 0] == 0
