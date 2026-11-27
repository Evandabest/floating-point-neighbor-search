"""Run staged experiments and write reusable, auditable measurements."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

import numpy as np

from .datasets import cases, make_dataset
from .faiss_checks import capabilities, float_search, hamming_check, load_faiss
from .methods import prepare_methods, time_method
from .reference import evaluate_query, exact_squared_distances


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def provenance():
    root = Path(__file__).resolve().parents[2]
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None
    sources = sorted((root / "src").rglob("*.py"))
    digest = hashlib.sha256()
    for path in sources:
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return {"git_commit": git("rev-parse", "HEAD"), "git_status": git("status", "--porcelain"),
            "source_sha256": digest.hexdigest()}


def input_rows(stored, ideal, common):
    rows = []
    for i in range(len(stored.numerators)):
        maximum = max(abs(stored.value(i, j) - ideal.value(i, j)) for j in range(stored.numerators.shape[1]))
        rows.append({**common, "query": i,
                     "storage_distance_error_max": float(maximum),
                     "storage_error_numerator": maximum.numerator,
                     "storage_error_denominator": maximum.denominator,
                     "stored_tie_count": len(stored.minima(i)),
                     "ideal_tie_count": len(ideal.minima(i)),
                     "same_nearest_set": stored.minima(i) == ideal.minima(i)})
    return rows


def summarize(rows, hamming):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["dtype"], row["method"])].append(row)
    result = []
    for (dtype, method), group in sorted(groups.items()):
        unique = [r for r in group if r["stored_tie_count"] == 1]
        errors = [r["absolute_error_max"] for r in group if r["absolute_error_max"] is not None]
        result.append({"dtype": dtype, "method": method, "queries": len(group),
                       "unique_stored_queries": len(unique),
                       "unique_stored_failures": sum(r["unique_stored_failure"] for r in unique),
                       "unique_stored_failure_rate": sum(r["unique_stored_failure"] for r in unique) / len(unique) if unique else None,
                       "tie_aware_stored_failures": sum(not r["correct_stored"] for r in group),
                       "tie_aware_ideal_failures": sum(not r["correct_ideal"] for r in group),
                       "negative_distances": sum(r["negative_distances"] for r in group),
                       "nonfinite_distances": sum(r["nonfinite_distances"] for r in group),
                       "max_absolute_error": max(errors) if errors else None})
    return {"distance_groups": result, "hamming_queries": len(hamming),
            "hamming_distance_failures": sum(not r["exact_distance_agreement"] for r in hamming),
            "hamming_nearest_failures": sum(not r["correct_nearest"] for r in hamming),
            "interpretation": "Descriptive results for this synthetic parameter grid; group totals combine different families and conditions. Use measurements.csv to stratify."}


def run(output, *, dimensions=(64,), seeds=(7,), n_database=256, n_queries=8,
        repeats=10, use_faiss=True, max_cases=None, families=None):
    if repeats < 1 or n_queries < 1 or n_database < 2 * n_queries:
        raise ValueError("Positive repeats/queries and database size >= 2 * queries are required")
    if not dimensions or any(d < 1 for d in dimensions) or not seeds:
        raise ValueError("Provide positive dimensions and at least one seed")
    if max_cases is not None and max_cases < 1:
        raise ValueError("max_cases must be positive")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)  # A run must never overwrite another run.
    (output / "cases").mkdir()
    started = perf_counter()
    faiss = load_faiss() if use_faiss else None
    metadata = {"schema_version": 1, "status": "running",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "config": {"dimensions": list(dimensions), "seeds": list(seeds), "database_size": n_database,
                           "queries": n_queries, "repeats": repeats, "families": families, "max_cases": max_cases},
                "environment": {"python": sys.version, "numpy": np.__version__,
                                "os": platform.platform(), "machine": platform.machine(),
                                "processor": platform.processor(), "logical_cpus": os.cpu_count(),
                                "thread_environment": {key: os.environ.get(key) for key in (
                                    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")},
                                "numpy_blas": str(np.__config__.CONFIG.get("Build Dependencies", {}))},
                "faiss": capabilities(faiss), "provenance": provenance(),
                "reference": "Exact dyadic rationals using arbitrary-precision integers",
                "tie_policy": "Any exact minimizing candidate is correct; unique minima reported separately",
                "timing": "10 repeats by default after one warm-up; FAISS one CPU thread; NumPy BLAS settings recorded, not forced"}
    write_json(output / "metadata.json", metadata)
    measurements, timings, storage, failures = [], [], [], []
    complete = 0
    try:
        for case in cases(dimensions, seeds):
            if families and case.family not in families:
                continue
            if max_cases is not None and complete >= max_cases:
                break
            iq, idb = make_dataset(case, n_database, n_queries)
            ideal_ref = exact_squared_distances(iq, idb)
            arrays = {"ideal_queries": iq, "ideal_database": idb, **ideal_ref.archive("ideal")}
            common = {**case.metadata(), "database_size": n_database, "query_count": n_queries}
            for dtype in ("float32", "float64"):
                methods, conversion_ns = prepare_methods(iq, idb, dtype, case.offset)
                stored_ref = exact_squared_distances(methods[0].queries, methods[0].database)
                before_ref = exact_squared_distances(methods[3].queries, methods[3].database)
                arrays.update(stored_ref.archive(dtype + "_stored"))
                arrays.update(before_ref.archive(dtype + "_center_before"))
                storage.extend(input_rows(stored_ref, ideal_ref, {**common, "dtype": dtype}))
                for method in methods:
                    values, samples = time_method(method, repeats)
                    ref = before_ref if method.input_condition == "centered_before_storage" else stored_ref
                    base = {**common, "dtype": dtype, "method": method.name,
                            "input_condition": method.input_condition, "conversion_ns": conversion_ns,
                            "preparation_ns": method.preparation_ns, "output_dtype": str(values.dtype),
                            "distance_visibility": "raw", "blas_threshold_override": None}
                    arrays[dtype + "_" + method.name] = values
                    for i in range(n_queries):
                        row = {**base, **evaluate_query(values[i], ref, ideal_ref, i)}
                        measurements.append(row)
                        if not row["correct_stored"] and len(failures) < 25:
                            failures.append(row)
                    timings.extend({**common, "dtype": dtype, "method": method.name,
                                    "scope": "unsorted_distance_matrix", "repeat": i, "elapsed_ns": t}
                                   for i, t in enumerate(samples))
                if faiss is not None and dtype == "float32":
                    for name, threshold in (("faiss_threshold_high", 2 ** 30), ("faiss_threshold_low", 1)):
                        values, selected, samples = float_search(faiss, methods[0].queries, methods[0].database, threshold, repeats)
                        arrays[name] = values
                        arrays[name + "_selected_ids"] = selected
                        base = {**common, "dtype": dtype, "method": name, "input_condition": "stored_original",
                                "conversion_ns": conversion_ns, "preparation_ns": 0, "output_dtype": str(values.dtype),
                                "distance_visibility": "API output; internal negative values may be clipped",
                                "blas_threshold_override": threshold}
                        measurements.extend({**base, **evaluate_query(values[i], stored_ref, ideal_ref, i, int(selected[i]))}
                                            for i in range(n_queries))
                        timings.extend({**common, "dtype": dtype, "method": name,
                                        "scope": "faiss_sorted_all_neighbors", "repeat": i, "elapsed_ns": t}
                                       for i, t in enumerate(samples))
            np.savez_compressed(output / "cases" / (case.name + ".npz"), **arrays)
            complete += 1
            print(f"Completed {complete}: {case.name}", flush=True)
        if complete == 0:
            raise ValueError("No cases matched the selected families")
        hamming = []
        if faiss is not None:
            for bits in (64, 256, 512):
                rows, arrays, samples = hamming_check(faiss, bits, seeds[0], n_database, n_queries, repeats)
                hamming.extend(rows)
                np.savez_compressed(output / f"hamming_{bits}.npz", **arrays)
                timings.extend({**{key: None for key in timings[0]}, "case": f"hamming_{bits}",
                                "dimension": bits, "seed": seeds[0], "database_size": n_database,
                                "query_count": n_queries, "dtype": "uint8", "method": "faiss_binary_flat",
                                "scope": "faiss_sorted_all_neighbors", "repeat": i, "elapsed_ns": t}
                               for i, t in enumerate(samples))
        write_csv(output / "measurements.csv", measurements)
        write_csv(output / "timings.csv", timings)
        write_csv(output / "storage.csv", storage)
        write_csv(output / "hamming.csv", hamming)
        write_json(output / "failure_examples.json", failures)
        summary = summarize(measurements, hamming)
        write_json(output / "summary.json", summary)
        metadata.update(status="complete", completed_cases=complete, elapsed_seconds=perf_counter() - started,
                        completed_at=datetime.now(timezone.utc).isoformat())
    except Exception as exc:
        metadata.update(status="failed", completed_cases=complete, error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        write_json(output / "metadata.json", metadata)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("pilot", "main"), default="pilot")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dimensions", nargs="+", type=int)
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--database-size", type=int)
    parser.add_argument("--queries", type=int)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--skip-faiss", action="store_true")
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--families", nargs="+", choices=("ordinary", "offset", "ranking_gap", "input_resolution"))
    args = parser.parse_args(argv)
    main_profile = args.profile == "main"
    output = args.output or Path("results") / (args.profile + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    run(output, dimensions=args.dimensions or ([64, 256] if main_profile else [64]),
        seeds=args.seeds or ([7, 19, 43] if main_profile else [7]),
        n_database=args.database_size if args.database_size is not None else (1000 if main_profile else 256),
        n_queries=args.queries if args.queries is not None else (32 if main_profile else 8),
        repeats=args.repeats, use_faiss=not args.skip_faiss, max_cases=args.max_cases, families=args.families)
    print(f"Saved results to {output}")


if __name__ == "__main__":
    main()
