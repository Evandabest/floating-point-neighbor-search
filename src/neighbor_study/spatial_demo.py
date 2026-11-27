"""A true 3D cancellation example, exported independently of any renderer."""

import argparse
import json
from pathlib import Path

import numpy as np

from .methods import direct, expanded, expanded_full64
from .reference import exact_squared_distances


def spatial_case(offset_exponent=16):
    if not 0 <= offset_exponent <= 30:
        raise ValueError("Offset exponent must be between 0 and 30")
    origin = float(2 ** offset_exponent)
    iq = np.full((1, 3), origin, dtype=np.float64)
    relative = np.array([[2, 1, -1], [1, 0, 0], [-2, 2, 1],
                         [3, -1, 2], [-3, -2, -1], [1, -3, 2]], dtype=np.float64)
    ideal_db = iq + relative
    q, db = iq.astype(np.float32), ideal_db.astype(np.float32)
    ideal = exact_squared_distances(iq, ideal_db)
    stored = exact_squared_distances(q, db)
    center = np.float32(origin)
    modes = {}
    for name, values in [
        ("direct32", direct(q, db)),
        ("expanded32", expanded(q, db)),
        ("centered_expanded32", expanded(q - center, db - center)),
        ("expanded64_on_stored32", expanded_full64(q, db)),
    ]:
        values = values[0]
        chosen = int(np.argmin(values))
        modes[name] = {
            "squared_distances": [float(v) for v in values],
            "selected_id": chosen,
            "computed_minimum_ids": np.flatnonzero(values == values.min()).tolist(),
            "correct_stored": chosen in stored.minima(0),
            "correct_ideal": chosen in ideal.minima(0),
        }
    return {
        "schema_version": 1, "dimension": 3, "offset_exponent": offset_exponent,
        "arithmetic_input_dtype": "float32", "original_query": iq[0].tolist(),
        "original_database": ideal_db.tolist(),
        "stored_query": q[0].astype(np.float64).tolist(),
        "stored_database": db.astype(np.float64).tolist(),
        "display_query_local": [0.0, 0.0, 0.0],
        "display_ideal_database_local": relative.tolist(),
        # Shift in float64 for DISPLAY only, after defining the experiment.
        "display_stored_database_local": (db.astype(np.float64) - q[0].astype(np.float64)).tolist(),
        "display_note": "Local display coordinates do not replace inputs to any distance kernel. Scene geometry uses no dimensionality reduction.",
        "ideal_nearest_ids": ideal.minima(0), "stored_nearest_ids": stored.minima(0),
        "exact_ideal_squared_distances": [str(ideal.value(0, j)) for j in range(len(db))],
        "exact_stored_squared_distances": [str(stored.value(0, j)) for j in range(len(db))],
        "modes": modes,
        "scope": "Constructed three-dimensional teaching example; separate from the 64/256-dimensional benchmark.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offset-exponent", type=int, default=16)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    value = spatial_case(args.offset_exponent)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(args.output)


if __name__ == "__main__":
    main()
