# Centered precision followup

This targeted follow-up uses all 32 queries in each of six previously examined
256-dimensional cases: seeds 7, 19, and 43, offsets 256 and 4,096, and a planted
coordinate separation increment of 1/4,096. It is a mechanism study on existing
data, not held-out validation.

The following are failures against the exact geometry of each condition's stored
inputs. Ties are accepted separately; centering order changes which distinctions
survive in float32, so the denominators differ.

| Arithmetic | Center after storage | Center before storage |
| --- | --- | --- |
| Expanded float32 identity | 25 / 143 | 36 / 192 |
| Matched explicit float32 products and sums | 25 / 143 | 36 / 192 |
| Float32 products with float64 sums | 0 / 143 | 0 / 192 |
| Float64 products and sums | 0 / 143 | 0 / 192 |
| Float64 products and sums then float32 output | 0 / 143 | 0 / 192 |
| Direct float32 differences | 0 / 143 | 0 / 192 |

Widening products and sums produced zero distance error relative to stored inputs
in this cohort. Widening only the sums left a maximum absolute squared-distance
error of 5.960464477539063e-8, but no ranking failures. Casting the widened result
back to float32 introduced some distance rounding without changing the nearest
neighbor in these cases.

All methods that center after storage still missed the ideal answer on 22 of 192
queries because the original conversion had already removed distinctions. Wider
arithmetic cannot recover those missing input bits.

The explicit product-and-sum implementation differs from the baseline matrix
multiplication kernel, so timings are not a speed comparison. A matched explicit
float32 reduction reproduced the 25 and 36 failures, while its float64 reduction
variant eliminated them. This control supports the effect of intermediate
precision in this implementation and cohort.

The controlled run contains 2,304 per-query measurements across six methods,
two centering conditions, and six cases. It ran from the committed source revision
recorded in metadata.json. The first exploratory follow-up is retained in Git
history; these files describe the subsequent run with the matched control.

`summary.json`, `metadata.json`, and `by_seed.csv` retain totals, environment,
source revision, and per-seed results. Full query measurements, timings, and
computed distance matrices remain in the local ignored results directory.

```sh
python -m neighbor_study.followup \
  --run results/preliminary-main-2026-11-27 \
  --output results/centered-precision-followup-reproduction
```
