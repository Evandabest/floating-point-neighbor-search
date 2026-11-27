"""Test wider intermediates in the centered small-gap cases from a completed run."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np

from .methods import (Method, direct, expanded, expanded_explicit32, expanded_full64,
                      expanded_full64_output32, expanded_sum64, time_method)
from .reference import ExactDistances, evaluate_query
from .runner import provenance, write_csv, write_json


def from_archive(archive, prefix):
    nums = archive[prefix + "_numerators"]
    integers = np.asarray([int(v) for v in nums.flat], dtype=object).reshape(nums.shape)
    return ExactDistances(integers, int(archive[prefix + "_denominator"]))


def followup(source, output, repeats=10):
    source, output = Path(source), Path(output)
    if repeats < 1:
        raise ValueError("Repeat count must be positive")
    parent = json.loads((source / "metadata.json").read_text())
    if parent["status"] != "complete":
        raise ValueError("A completed parent run is required")
    with (source / "measurements.csv").open() as stream:
        parent_rows = list(csv.DictReader(stream))
    selected = {}
    for row in parent_rows:
        # Include ALL queries in these cases, not only previously failing ones.
        if row["family"] == "ranking_gap" and row["dimension"] == "256" and row["gap_exponent"] == "-12":
            selected[row["case"]] = row
    if not selected:
        raise ValueError("Parent run has no 256-dimensional ranking-gap cases with exponent -12")
    output.mkdir(parents=True, exist_ok=False)
    (output / "cases").mkdir()
    started = perf_counter()
    metadata = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
                "provenance": provenance(), "parent_provenance": parent["provenance"],
                "environment": {"python": sys.version, "numpy": np.__version__,
                                "platform": platform.platform(), "machine": platform.machine()},
                "selection": "All queries in dimension 256, ranking_gap family, gap exponent -12; all parent seeds and offsets",
                "validation_scope": "Targeted follow-up on previously examined data, not held-out validation",
                "repeats": repeats, "centering": "Known common offset; input storage remains float32",
                "timing_limit": "Different reduction implementations; no speedup inference"}
    write_json(output / "metadata.json", metadata)
    rows, timings = [], []
    completed = 0
    try:
        for case, parent_row in sorted(selected.items()):
            with np.load(source / "cases" / (case + ".npz"), allow_pickle=False) as archive:
                iq, db = archive["ideal_queries"], archive["ideal_database"]
                ideal = from_archive(archive, "ideal")
                stored = from_archive(archive, "float32_stored")
                before = from_archive(archive, "float32_center_before")
            center = float(parent_row["offset"])
            conditions = {
                "center_after": (iq.astype(np.float32) - np.float32(center), db.astype(np.float32) - np.float32(center), stored),
                "center_before": ((iq - center).astype(np.float32), (db - center).astype(np.float32), before),
            }
            arrays = {}
            for condition, (queries, database, reference) in conditions.items():
                arrays[condition + "_queries"] = queries
                arrays[condition + "_database"] = database
                arrays.update(reference.archive(condition + "_reference"))
                for name, kernel, products, accumulation, out in [
                    ("expanded32", expanded, "float32", "float32", "float32"),
                    ("products32_sum32", expanded_explicit32, "float32", "float32", "float32"),
                    ("products32_sum64", expanded_sum64, "float32", "float64", "float64"),
                    ("expanded64", expanded_full64, "float64", "float64", "float64"),
                    ("expanded64_output32", expanded_full64_output32, "float64", "float64", "float32"),
                    ("direct32", direct, "float32", "float32", "float32"),
                ]:
                    method = Method(name, queries, database, kernel, condition)
                    values, samples = time_method(method, repeats)
                    arrays[condition + "_" + name] = values
                    common = {"case": case, "seed": parent_row["seed"], "offset": center,
                              "condition": condition, "method": name, "input_dtype": "float32",
                              "products_dtype": products, "accumulation_dtype": accumulation,
                              "output_dtype": out}
                    for i in range(len(queries)):
                        rows.append({**common, **evaluate_query(values[i], reference, ideal, i)})
                    timings.extend({**common, "repeat": i, "elapsed_ns": time} for i, time in enumerate(samples))
            np.savez_compressed(output / "cases" / (case + ".npz"), **arrays)
            completed += 1
            print(f"Completed follow-up {completed}/{len(selected)}: {case}", flush=True)
        groups = defaultdict(list)
        for row in rows:
            groups[(row["condition"], row["method"])].append(row)
        summary = []
        for (condition, method), group in sorted(groups.items()):
            unique = [r for r in group if r["stored_tie_count"] == 1]
            summary.append({"condition": condition, "method": method, "queries": len(group),
                            "unique_queries": len(unique),
                            "unique_failures": sum(r["unique_stored_failure"] for r in unique),
                            "ideal_failures": sum(not r["correct_ideal"] for r in group),
                            "max_absolute_error": max(r["absolute_error_max"] for r in group)})
        write_csv(output / "measurements.csv", rows)
        write_csv(output / "timings.csv", timings)
        write_json(output / "summary.json", summary)
        metadata.update(status="complete", completed_cases=completed, measurement_rows=len(rows),
                        elapsed_seconds=perf_counter() - started)
    except Exception as exc:
        metadata.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        write_json(output / "metadata.json", metadata)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(followup(args.run, args.output, args.repeats), indent=2))


if __name__ == "__main__":
    main()
