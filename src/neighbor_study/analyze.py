"""Stratify completed runs and create preliminary scientific comparison plots."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import shutil
import statistics

from .runner import write_csv, write_json


def aggregate(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    results = []
    for key, group in sorted(groups.items()):
        unique = [r for r in group if int(r["stored_tie_count"]) == 1]
        failures = sum(r["unique_stored_failure"] == "True" for r in unique)
        errors = [float(r["absolute_error_max"]) for r in group if r["absolute_error_max"]]
        results.append({**dict(zip(keys, key)), "queries": len(group),
                        "unique_queries": len(unique), "unique_failures": failures,
                        "unique_failure_rate": failures / len(unique) if unique else None,
                        "stored_failures": sum(r["correct_stored"] != "True" for r in group),
                        "ideal_failures": sum(r["correct_ideal"] != "True" for r in group),
                        "ideal_failure_rate": sum(r["correct_ideal"] != "True" for r in group) / len(group),
                        "negative_distances": sum(int(r["negative_distances"]) for r in group),
                        "nonfinite_distances": sum(int(r["nonfinite_distances"]) for r in group),
                        "median_max_absolute_error": statistics.median(errors) if errors else None,
                        "max_absolute_error": max(errors) if errors else None})
    return results


def plots(rows, directory):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    groups = aggregate(rows, ["family", "dimension", "dtype", "method", "offset_exponent"])
    dims = sorted({int(r["dimension"]) for r in rows})
    palette = {"direct": "#2463a1", "expanded": "#c14d20", "center_after": "#25825b", "center_before": "#7752a1"}
    labels = {"direct": "Direct differences", "expanded": "Expanded identity",
              "center_after": "Center after storage", "center_before": "Center before storage"}
    def series(dim, dtype, method, key):
        points = sorted([r for r in groups if r["family"] == "offset" and int(r["dimension"]) == dim
                         and r["dtype"] == dtype and r["method"] == method], key=lambda r: int(r["offset_exponent"]))
        return ([2 ** int(r["offset_exponent"]) for r in points],
                [float("nan") if r[key] is None else r[key] for r in points])
    def xaxis(ax):
        exps = sorted({int(r["offset_exponent"]) for r in groups if r["family"] == "offset"})
        ax.set_xscale("log", base=2)
        ax.set_xticks([2 ** e for e in exps], [f"$2^{{{e}}}$" for e in exps])
        ax.set_xlabel("Common coordinate offset")
        ax.grid(alpha=.2)
        ax.spines[["top", "right"]].set_visible(False)

    plt.rcParams.update({"font.size": 10, "axes.titlesize": 12, "figure.dpi": 120})
    for field, filename, title in [
        ("unique_failure_rate", "ranking_failures.png", "Preliminary ranking failures on unique stored-input neighbors"),
        ("median_max_absolute_error", "distance_error.png", "Preliminary distance error across offset cases"),
    ]:
        fig, axes = plt.subplots(len(dims), 2, figsize=(11, 3.5 * len(dims)), squeeze=False)
        for i, dim in enumerate(dims):
            for j, dtype in enumerate(("float32", "float64")):
                ax = axes[i, j]
                for method in ("direct", "expanded", "center_after"):
                    x, y = series(dim, dtype, method, field)
                    ax.plot(x, y, marker="o", markersize=4, color=palette[method], label=labels[method])
                ax.set_title(f"{dtype}, dimension {dim}")
                xaxis(ax)
                if field == "unique_failure_rate":
                    ax.set_ylim(-.04, 1.04)
                    ax.yaxis.set_major_formatter(PercentFormatter(1))
                    ax.set_ylabel("Unique-neighbor failure rate")
                else:
                    ax.set_yscale("symlog", linthresh=1e-6)
                    ax.set_ylabel("Median per-query maximum absolute error")
        handles, names = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, names, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(.5, .035))
        fig.suptitle(title, y=.99)
        note = ("Gaps mean there were no unique stored neighbors. Points pool the recorded seeds; this is a synthetic stress grid."
                if field == "unique_failure_rate" else
                "Errors are in squared-distance units. Symmetric log scale has a linear region within ±10⁻⁶, including exact zero.")
        fig.text(.5, .01, note, ha="center", fontsize=9)
        fig.tight_layout(rect=(0, .10, 1, .95))
        fig.savefig(directory / filename, dpi=180)
        plt.close(fig)

    fig, axes = plt.subplots(1, len(dims), figsize=(5.5 * len(dims), 4.5), squeeze=False)
    for ax, dim in zip(axes[0], dims):
        # All methods here are judged against the SAME original ideal geometry.
        for method in ("direct", "expanded", "center_after", "center_before"):
            x, y = series(dim, "float32", method, "ideal_failure_rate")
            style = {"direct": "-", "expanded": "-", "center_after": "--", "center_before": ":"}[method]
            ax.plot(x, y, style, marker="o", markersize=4, color=palette[method], label=labels[method])
        xaxis(ax)
        ax.set_ylim(-.04, 1.04)
        ax.set_title(f"float32, dimension {dim}")
        ax.set_ylabel("Failure against ideal nearest-neighbor set")
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    fig.suptitle("Preliminary effect of centering before and after storage", y=.99)
    handles, names = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, names, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.5, .06))
    fig.text(.5, .015, "Overlapping direct / center-after lines are expected when both preserve stored geometry. Before-storage centering changes the inputs.", ha="center", fontsize=8)
    fig.tight_layout(rect=(0, .20, 1, .92))
    fig.savefig(directory / "storage_and_centering.png", dpi=180)
    plt.close(fig)


def analyze(run_dir, output, *, make_plots=True):
    run_dir, output = Path(run_dir), Path(output)
    metadata = json.loads((run_dir / "metadata.json").read_text())
    if metadata["status"] != "complete":
        raise ValueError("Only completed runs can be analyzed")
    with (run_dir / "measurements.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("The completed run has no measurements")
    output.mkdir(parents=True, exist_ok=False)
    grouped = aggregate(rows, ["family", "dimension", "seed", "dtype", "method"])
    offset_groups = aggregate(rows, ["family", "dimension", "dtype", "method", "offset_exponent", "gap_exponent"])
    write_csv(output / "stratified.csv", grouped)
    write_csv(output / "parameter_groups.csv", offset_groups)
    for name in ("metadata.json", "summary.json"):
        shutil.copyfile(run_dir / name, output / name)
    violations = [r for r in rows if r["margin_guarantee"] == "True" and r["correct_stored"] != "True"]
    status = {"measurement_rows": len(rows), "case_count": metadata["completed_cases"],
              "margin_guarantee_violations": len(violations),
              "nonfinite_distance_count": sum(int(r["nonfinite_distances"]) for r in rows),
              "ordinary_unique_failures": sum(r["unique_stored_failure"] == "True" for r in rows if r["family"] == "ordinary")}
    write_json(output / "validation.json", status)
    summary = json.loads((run_dir / "summary.json").read_text())
    lines = ["# Preliminary results", "", "## Run configuration", "",
             f"Completed {metadata['completed_cases']} cases with {metadata['config']['database_size']} database vectors, "
             f"{metadata['config']['queries']} queries per case, dimensions {metadata['config']['dimensions']}, "
             f"and seeds {metadata['config']['seeds']}. Each method had one warm-up and {metadata['config']['repeats']} timing repetitions.", "",
             f"Source revision: `{metadata['provenance']['git_commit']}`. Runtime: {metadata['elapsed_seconds']:.1f} seconds.", "",
             "## Descriptive totals", "",
             "| Dtype | Method | Unique stored-input failures | Failures against original ideal geometry |",
             "| --- | --- | --- | --- |"]
    for group in summary["distance_groups"]:
        lines.append(f"| {group['dtype']} | {group['method']} | {group['unique_stored_failures']} / {group['unique_stored_queries']} | {group['tie_aware_ideal_failures']} / {group['queries']} |")
    lines += ["", "Unique-input denominators can differ after preprocessing. The ideal column always compares with the original ideal geometry.", "",
              "## Validation", "", f"- Measurement rows: {len(rows):,}.",
              f"- Sufficient ranking-margin guarantee violations: {len(violations)}.",
              f"- Nonfinite computed distance outputs: {status['nonfinite_distance_count']}.",
              f"- Unique-neighbor failures in ordinary-scale controls: {status['ordinary_unique_failures']}.",
              f"- Hamming queries: {summary['hamming_queries']}; distance disagreements: {summary['hamming_distance_failures']}; nearest-neighbor failures: {summary['hamming_nearest_failures']}.", "",
              "## Interpretation limits", "",
              "These are results on a deliberately difficult synthetic grid, not estimates of real-world error rates. "
              "Compare `stratified.csv` across seeds, dimensions, and families. `parameter_groups.csv` preserves offsets and gap settings. "
              "Centering before storage changes what is retained in the input. Centering afterward cannot restore lost coordinates. "
              "FAISS thresholds are explicit overrides, not a claim about its default path. FAISS can clip negative internal distance estimates.", "",
              "NumPy and FAISS timing workloads differ. No cross-library speedup is inferred. GPU experiments were not run. "
              "The Hamming check uses only the first configured seed, across 64-, 256-, and 512-bit codes; it tests integer arithmetic rather than encoding quality.", "",
              "## Reproduction", "", "```sh", "python -m neighbor_study --profile main", "python -m neighbor_study.analyze results/YOUR_RUN --output benchmarks/YOUR_ANALYSIS", "```", "",
              "Install the `plots` extra to render comparison figures. Raw measurements and exact reference arrays remain in the local ignored results directory."]
    (output / "README.md").write_text("\n".join(lines) + "\n")
    if make_plots:
        plots(rows, output)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()
    print(json.dumps(analyze(args.run, args.output, make_plots=not args.no_plots), indent=2))


if __name__ == "__main__":
    main()
