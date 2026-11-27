# Preliminary results

## Run configuration

Completed 96 cases with 1000 database vectors, 32 queries per case, dimensions [64, 256], and seeds [7, 19, 43]. Each method had one warm-up and 10 timing repetitions.

Source revision: `db1e0fa592958b454dada58d0a8971fe8ce16565`. Runtime: 615.3 seconds.

## Descriptive totals

| Dtype | Method | Unique stored-input failures | Failures against original ideal geometry |
| --- | --- | --- | --- |
| float32 | center_after | 25 / 2154 | 754 / 3072 |
| float32 | center_before | 36 / 3072 | 36 / 3072 |
| float32 | direct | 0 / 2154 | 729 / 3072 |
| float32 | expanded | 1034 / 2154 | 1902 / 3072 |
| float32 | faiss_threshold_high | 0 / 2154 | 729 / 3072 |
| float32 | faiss_threshold_low | 1130 / 2154 | 1997 / 3072 |
| float64 | center_after | 0 / 3072 | 0 / 3072 |
| float64 | center_before | 0 / 3072 | 0 / 3072 |
| float64 | direct | 0 / 3072 | 0 / 3072 |
| float64 | expanded | 727 / 3072 | 727 / 3072 |

Unique-input denominators can differ after preprocessing. The ideal column always compares with the original ideal geometry.

## Validation

- Measurement rows: 30,720.
- Sufficient ranking-margin guarantee violations: 0.
- Nonfinite computed distance outputs: 0.
- Unique-neighbor failures in ordinary-scale controls: 0.
- Hamming queries: 96; distance disagreements: 0; nearest-neighbor failures: 0.

## Findings across seeds and dimensions

The uncentered expanded identity changed unique nearest-neighbor answers in
every tested seed and dimension for both dtypes. Float32 direct differences had
zero stored-input ranking failures across all six seed/dimension combinations.
The float64 direct and centered methods also had no ranking failures on this grid.
Increasing precision delayed sensitivity to large offsets, but did not protect
the uncentered identity at every tested scale.

The larger run exposed a limitation absent from the small pilot: float32 centering
still produced ranking failures at dimension 256 when the planted candidates'
coordinate separation increment was 1/4096. Centering after storage failed on
25 unique-neighbor queries; centering before storage failed on 36. Their different
stored geometries and tie counts give different denominators, so these totals
alone do not establish that one centering order has worse arithmetic.

In one recorded case, the exact nearest squared distance was 1 and the next
distance was 16785409/16777216, approximately 1.0004883409. The centered expanded
float32 calculation returned 1.0 for both. This created a computed tie where the
exact reference had a unique answer. The selected candidate was the farther one.
See `center_after_failure.json` and `center_before_failure.json` for exact details.

All 96 Hamming queries matched the integer reference for all 1,000 candidates,
giving 96,000 agreeing candidate distances. The ordinary-scale controls and the
sufficient ranking-margin checks showed no violations. These checks support
the internal consistency of this run without making the difficult synthetic
inputs representative of real-world search data.

## Next experiment

The most useful follow-up is a focused study of the centered 256-dimensional
small-gap cases: compare direct differences with centered norm evaluation in
float32 and with float64 accumulation. Measure whether widening the intermediate
calculations removes the spurious ties. This isolates a remaining mechanism
before expanding the study to real data or GPU performance.

## Interpretation limits

These are results on a deliberately difficult synthetic grid, not estimates of real-world error rates. Compare `stratified.csv` across seeds, dimensions, and families. `parameter_groups.csv` preserves offsets and gap settings. Centering before storage changes what is retained in the input. Centering afterward cannot restore lost coordinates. FAISS thresholds are explicit overrides, not a claim about its default path. FAISS can clip negative internal distance estimates.

NumPy and FAISS timing workloads differ. No cross-library speedup is inferred. GPU experiments were not run. The Hamming check uses only the first configured seed, across 64-, 256-, and 512-bit codes; it tests integer arithmetic rather than encoding quality.

A drop in stored-reference error at very large offsets can occur because many distinct ideal inputs collapse to identical stored coordinates. Read the ideal-geometry comparison alongside the arithmetic-error plot; a small arithmetic error alone does not establish preservation of the original answer.

## Reproduction

```sh
python -m neighbor_study --profile main
python -m neighbor_study.analyze results/YOUR_RUN --output benchmarks/YOUR_ANALYSIS
```

Install the `plots` extra to render comparison figures. Raw measurements and exact reference arrays remain in the local ignored results directory.

## Comparison figures

- [Ranking failures by offset](ranking_failures.png)
- [Distance error by offset](distance_error.png)
- [Centering before and after storage](storage_and_centering.png)
- [Centering limits with small ranking gaps](centering_limits.png)
