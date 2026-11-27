# Three dimensional numerical examples

These fixtures contain actual three-dimensional coordinates and independent exact
distance references. They are teaching examples separate from the larger benchmark.

`cancellation.json` places a query and six candidate points near an origin of
65,536 in each coordinate. Exact squared distances are 6, 1, 9, 14, 14, and 14.
Direct float32 differences and centered evaluation select candidate 1. The
uncentered expanded float32 identity returns zero for all candidates and selects
candidate 0, which is farther away.

`storage-collapse.json` moves the same ideal configuration to an origin of
1,073,741,824. The float32 coordinates collapse to the same point. The ideal
configuration still has candidate 1 as its unique nearest neighbor, while all
six candidates are exact ties in the stored geometry. Widening arithmetic after
storage cannot restore the missing positions.

## Rendering contract

Use the supplied `display_*_local` coordinates for rendering. They remove the
common origin in float64 for display only. They never replace the inputs used to
produce the recorded arithmetic results. Large world coordinates must not be
passed directly to a float32 graphics pipeline and then interpreted as evidence
of numerical behavior in the search algorithm.

Show ideal and stored geometry as separate layers. Keep equal spatial scales,
label candidate IDs, and pair the scene with exact and computed squared-distance
readouts. Preserve raw negative estimates and expose computed ties rather than
presenting one selected ID as evidence of a unique computed minimum.

The browser can render the precomputed JSON; no GPU computation or build of
FAISS is required. A future origin slider can select a precomputed grid of these
fixtures. Changing the camera should never change the recorded calculation.

For the original 64/256-dimensional data, any PCA or other 3D projection must be
labeled as a projection. Rankings and distances must still come from the full
original space. A separate 3D parameter plot could instead use offset, ranking
gap, and error or failure rate as its axes, with dtype and dimension as filters.

```sh
python -m neighbor_study.spatial_demo --offset-exponent 16 --output cancellation.json
python -m neighbor_study.spatial_demo --offset-exponent 30 --output storage-collapse.json
```
