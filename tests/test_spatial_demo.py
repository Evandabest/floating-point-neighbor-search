import json

from neighbor_study.spatial_demo import spatial_case


def test_true_3d_counterexample_has_a_unique_exact_nearest_neighbor():
    example = spatial_case(16)
    assert example["dimension"] == 3
    assert example["exact_stored_squared_distances"] == ["6", "1", "9", "14", "14", "14"]
    assert example["stored_nearest_ids"] == [1]
    assert example["modes"]["direct32"]["correct_stored"]
    assert example["modes"]["centered_expanded32"]["correct_stored"]
    wrong = example["modes"]["expanded32"]
    assert wrong["squared_distances"] == [0.0] * 6
    assert not wrong["correct_stored"]
    assert wrong["computed_minimum_ids"] == list(range(6))
    json.dumps(example, allow_nan=False)


def test_display_origin_shift_does_not_repair_input_storage_loss():
    example = spatial_case(30)
    assert example["ideal_nearest_ids"] == [1]
    assert example["stored_nearest_ids"] == list(range(6))
    assert example["display_stored_database_local"] == [[0.0, 0.0, 0.0]] * 6
    assert example["display_ideal_database_local"][1] == [1.0, 0.0, 0.0]
    assert example["modes"]["expanded64_on_stored32"]["correct_stored"]
    assert not example["modes"]["expanded64_on_stored32"]["correct_ideal"]
