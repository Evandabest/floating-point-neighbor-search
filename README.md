# Floating point error in nearest neighbor search

An individual CSC301 Scientific Programming project investigating when rounding
and cancellation change nearest-neighbor results. The study compares direct
squared differences, the norm-and-dot-product identity, and centering in float32
and float64. Exact integer arithmetic supplies independent reference distances.

The project connects to my contributions to FAISS, including the
[Apple Silicon Metal backend](https://github.com/facebookresearch/faiss/pull/5144)
and [binary Hamming search](https://github.com/facebookresearch/faiss/pull/5759).
Existing open-source implementations supply context; the experiments and analysis
in this repository are the course project.

## Scope

- Separate input storage error from distance evaluation error.
- Measure distance errors and tie-aware nearest-neighbor correctness.
- Compare centering before and after conversion to lower precision.
- Check FAISS CPU behavior and exact integer Hamming search when available.
- Preserve measurements for a later visualization.

## Run the study

Python 3.11 or newer is required. From this repository:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev,notebook]'
.venv/bin/python -m pytest -q
.venv/bin/python -m neighbor_study --profile pilot
```

Install the `faiss` extra to add CPU FAISS checks:

```sh
.venv/bin/python -m pip install -e '.[faiss]'
```

An existing custom FAISS installation can be used instead. Do not replace a custom
Metal build with a packaged CPU wheel unless that is what you intend. Without
FAISS, the numerical experiments still run; metadata records its absence.
`--skip-faiss` explicitly disables those optional comparisons.

For the existing coursework environment, without installing the package:

```sh
PYTHONPATH=src ../CSC30100/.venv/bin/python -m neighbor_study --profile pilot
```

The pilot has 16 cases, dimension 64, seed 7, 256 database vectors, 8 queries,
and 10 timing repetitions after a warm-up. The main profile uses dimensions
64 and 256, seeds 7, 19, and 43, 1,000 database vectors, and 32 queries.
Exact references make the main sweep slower than an ordinary nearest-neighbor
benchmark. Set `--dimensions`, `--seeds`, `--database-size`, `--queries`, or
`--families` to run smaller controlled comparisons.

```sh
python -m neighbor_study --profile main
python -m neighbor_study --profile pilot --seeds 7 19 43
python -m neighbor_study --families offset --dimensions 64 --max-cases 3
```

Every run creates a new timestamped directory under `results/`. An explicit
`--output` path must not already exist. Raw results are ignored by Git. A failed
run keeps `metadata.json` with its failure status and any completed case archives.

## What is measured

`direct` subtracts coordinates before squaring and summing. `expanded` evaluates
the norm-and-dot-product identity. `center_after` subtracts the known common
offset **after** storing the coordinates in the tested dtype. `center_before`
subtracts the offset from the exactly representable ideal coordinates **before**
conversion. These last two conditions answer different questions: preprocessing
before storage can retain information that has already been lost in the original
float32 inputs. All kernels retain raw negative squared-distance estimates.

The exact reference lifts each stored binary floating-point coordinate to an
integer over a shared power-of-two denominator. Distance products and sums then
use arbitrary-precision Python integers. Independent `Fraction` subtraction tests
validate this reference. Float64 is not assumed to be exact in general.

- `correct_stored` evaluates the method against the exact geometry of its stored
  inputs. For `center_before`, this means the inputs stored after preprocessing.
- `correct_ideal` evaluates against the ideal geometry before storage.
- Any exact minimizing ID counts as correct. `unique_stored_failure` isolates
  queries with a single exact nearest neighbor; ties have their own counts.
- Absolute and relative errors compare squared distances. Relative errors omit
  zero reference distances and report their count.
- A sufficient stability condition is `gap > 2 * maximum absolute error` across
  all candidates. The runner evaluates that inequality with exact rationals.
- Error summaries are calculated exactly before conversion to floats for export.
  Percentiles are descriptive float summaries; exact reference numerators remain
  in the archives.

See [the experiment protocol](docs/EXPERIMENTS.md) for dataset controls and limits.

## FAISS comparisons

FAISS receives explicitly converted float32 inputs. CPU flat-search checks use
high and low overrides of `distance_compute_blas_threshold`, with the original
global threshold and thread count restored afterward. Threshold names describe
the requested configuration; the installed build determines the actual kernel.
The runner reconstructs distances by candidate ID while retaining **FAISS's own
selected ID** for ranking checks. Its API can clip negative internal estimates,
so an absence of negative API distances does not establish numerical stability.

FAISS timings retrieve all neighbors in sorted order. NumPy timings compute an
unsorted distance matrix. These are different workloads and **must not be used
as a direct CPU-library speed comparison**. Conversion and centering times are
stored separately. NumPy BLAS threads are not forced; environment and backend
details are recorded. Runtime measurements are preliminary.

Packed 64-, 256-, and 512-bit binary codes are checked against an independent
Python integer `bit_count` reference, including duplicate codes and exact ties.
This verifies Hamming-distance arithmetic. It makes no claim about preserving
Euclidean similarity after encoding. GPU experiments are not implemented in this
runner. GPU availability and FAISS compile options are recorded without assuming
that a Metal-enabled build exposes a usable GPU in the current session.

## Results and notebook

The [final report](report/report.pdf) and [LaTeX source](report/report.tex) expand
the presentation with six Matplotlib figures, numerical tables, exact-reference
methods, and interpretation limits. See the [report instructions](report/README.md)
for editing, building, and regenerating the exhibits from archived measurements.

Open [the study notebook](notebooks/study.ipynb) in Jupyter. It loads the most recent
completed run, or creates a pilot if none exists. It shows summary tables, a
reproducible failure example, input-storage effects, and Hamming correctness.
The notebook displays tables and examples.

Generate static preliminary comparison figures and stratified tables from a
completed run with the analysis command below. The interactive visualization is
still a separate later step.

```sh
python -m pip install -e '.[plots]'
python -m neighbor_study.analyze results/YOUR_RUN --output benchmarks/YOUR_ANALYSIS
```

The generated report includes the input grid, source revision, unique-neighbor
failure counts, and checks for ranking-margin guarantee violations. Plots compare
offset cases by dimension and dtype, and separate ideal-input correctness from
stored-input correctness. Synthetic stress-grid totals are not real-world error
rates.

The [preliminary main results](benchmarks/preliminary-main-2026-11-27/README.md)
cover 96 cases across three seeds and two dimensions. They include four comparison
figures and a centered float32 failure example that did not appear in the pilot.

The [targeted precision follow-up](benchmarks/centered-precision-followup-2026-11-27/README.md)
checks wider intermediate calculations on the remaining small-gap cases. Run it
against an existing main run with:

```sh
python -m neighbor_study.followup --run results/YOUR_MAIN_RUN --output results/YOUR_FOLLOWUP
```

[Verified 3D examples](benchmarks/spatial-demo-2026-11-27/README.md) provide renderer-independent
JSON for a later spatial visualizer. They demonstrate actual 3D cancellation and
input storage collapse, and separate display coordinates from calculation inputs.
The interactive interface itself has not been built.

Each completed run contains:

| File | Contents |
| --- | --- |
| `metadata.json` | Configuration, environment, source hash, Git revision and run status |
| `measurements.csv` | One row per query, case, dtype and method, including errors and rankings |
| `storage.csv` | Exact storage-induced distance distortion and changes to nearest-neighbor sets |
| `timings.csv` | Every timing repetition with an explicit workload scope |
| `hamming.csv` | Optional binary-search correctness and ties |
| `summary.json` | Descriptive totals by method and dtype |
| `failure_examples.json` | Up to 25 NumPy arithmetic failures for inspection |
| `cases/*.npz` | Ideal inputs, computed matrices and exact reference numerators/denominators |
| `hamming_*.npz` | Packed inputs, integer reference distances and optional FAISS outputs |

All NPZ arrays can be loaded with `allow_pickle=False`. Exact integers are stored
as decimal strings so the visualization can recover them without rounding.

No course documents or project-plan artifacts are included in this repository.
The study uses synthetic inputs, not classmates' work or private course data.

## Sources

- [FAISS FAQ on cancellation and distance accuracy](https://github.com/facebookresearch/faiss/wiki/FAQ)
- [FAISS binary indexes](https://github.com/facebookresearch/faiss/wiki/Binary-indexes)
- [NumPy summation precision](https://numpy.org/doc/stable/reference/generated/numpy.sum.html)
