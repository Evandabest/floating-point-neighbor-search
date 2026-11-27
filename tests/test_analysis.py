import pytest

from neighbor_study.analyze import aggregate


def row(**changes):
    return {"method": "direct", "stored_tie_count": "1", "unique_stored_failure": "False",
            "correct_stored": "True", "correct_ideal": "True", "absolute_error_max": "0.0",
            "negative_distances": "0", "nonfinite_distances": "0", **changes}


def test_aggregation_separates_ties_and_ideal_failures():
    data = [row(unique_stored_failure="True", correct_stored="False", absolute_error_max="3.0"),
            row(stored_tie_count="2", correct_ideal="False")]
    group = aggregate(data, ["method"])[0]
    assert group["unique_queries"] == 1
    assert group["unique_failure_rate"] == 1
    assert group["ideal_failure_rate"] == .5
    assert group["median_max_absolute_error"] == 1.5


def test_only_tied_queries_have_no_unique_failure_rate():
    group = aggregate([row(stored_tie_count="3")], ["method"])[0]
    assert group["unique_failure_rate"] is None
    assert group["ideal_failure_rate"] == 0
