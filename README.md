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

No course documents or project-plan artifacts are included in this repository.
Implementation and reproducibility instructions will be added with the experiments.

## Sources

- [FAISS FAQ on cancellation and distance accuracy](https://github.com/facebookresearch/faiss/wiki/FAQ)
- [FAISS binary indexes](https://github.com/facebookresearch/faiss/wiki/Binary-indexes)
- [NumPy summation precision](https://numpy.org/doc/stable/reference/generated/numpy.sum.html)
