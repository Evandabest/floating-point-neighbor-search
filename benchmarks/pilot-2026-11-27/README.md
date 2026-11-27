# Pilot measurements from November 27 2026

This pilot ran 16 synthetic cases in dimension 64 with seed 7, 256 database
vectors and 8 queries per case. Every timed method had one warm-up followed by
10 repetitions. There are 1,280 per-query floating-point measurement rows in the
local raw run, plus 24 binary-query checks across three code lengths.

The source revision was `490648bd9701a5b6365439b820f9547595d39f50`, with a clean
working tree. See metadata.json for the environment and exact source hash. The
installed FAISS 1.14.2 build advertises Metal support but reported zero available
GPUs. All FAISS comparisons here used CPU indexes. The installed binary's source
commit could not be established.

To reproduce the parameter grid from the repository:

```sh
python -m neighbor_study --profile pilot --output results/pilot-reproduction
```

## Observations

| Dtype | Method | Failures on unique exact stored neighbors | Failures against ideal geometry including ties |
| --- | --- | --- | --- |
| float32 | Direct differences | 0 / 92 | 26 / 128 |
| float32 | Expanded norm identity | 42 / 92 | 72 / 128 |
| float32 | Center after storage | 0 / 92 | 26 / 128 |
| float32 | Center before storage | 0 / 128 | 0 / 128 |
| float32 | FAISS with high threshold override | 0 / 92 | 26 / 128 |
| float32 | FAISS with low threshold override | 41 / 92 | 71 / 128 |
| float64 | Direct differences | 0 / 128 | 0 / 128 |
| float64 | Expanded norm identity | 27 / 128 | 27 / 128 |
| float64 | Center after storage | 0 / 128 | 0 / 128 |
| float64 | Center before storage | 0 / 128 | 0 / 128 |

The expanded formula produced negative squared-distance estimates on some cases.
The high and low FAISS thresholds select different requested configurations;
they do not characterize default FAISS behavior on arbitrary workloads.

The distinction between stored and ideal geometry matters. Some float32 cases
lost input differences during conversion. Direct differences and centering after
storage could then return a valid stored-input nearest neighbor while missing
the unique ideal answer. Centering before storage preserved those distinctions
in this grid. It is a different preprocessing condition, with its own reference.

All 24 Hamming queries agreed exactly with the independent integer reference
over all 256 candidates: 6,144 candidate distances, including deliberate duplicate
code ties. This checks binary arithmetic without making claims about an encoder.

These totals combine a deliberately difficult synthetic grid. They are not
estimates of real-world failure rates. The broader multi-seed, multi-dimension
main profile has not been run as part of this pilot. Timing scopes differ
between NumPy and FAISS, so no library speedup claim is made.

## Saved evidence

- `summary.json` contains the method totals.
- `metadata.json` records configuration and provenance.
- `failure-example.json` retains one failing query, the selected and true-nearest
  candidates, computed values, and exact reference numerators and denominator.
- The full local run remains in ignored `results/pilot-2026-11-27/`, including
  inputs, exact reference matrices, raw errors, and timing samples. The notebook
  can load it or regenerate a run on a fresh clone.
