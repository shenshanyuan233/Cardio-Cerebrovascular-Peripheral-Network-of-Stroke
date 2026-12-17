# Reproducibility notes

## Cohort and file count

The expected MTE input set used in the manuscript is:

- 58 participants: 26 controls and 32 participants with ischemic stroke
- 4 postures: `sit`, `sta`, `sup`, `tilt`
- 30 non-overlapping 10-s windows per participant–posture
- 6,960 five-node MTE matrices in total

Each `.mat` file contains `outputToStore.reshapedMtx`, a 5×5 directed MTE matrix with node order:

```text
ECG, ABP, L-MCA, R-MCA, RA
```

For matrix element `M(i,j)`, the information-transfer direction is `j -> i`.

## Four-node MCA node

The four-node representation merges L-MCA and R-MCA by averaging the corresponding rows and columns of the 5×5 matrix:

```text
groups = {ECG}, {ABP}, {L-MCA, R-MCA}, {RA}
M4(i,j) = mean(M5(groups{i}, groups{j}))
```

`matlab/utils/merge_node34.m` implements this operation.

## Validation completed

- `aggregate_networks.m` sums the 30 windows within each participant–posture cell and checks that every cell has exactly 30 windows.
- `combine_node_importance.m` reproduces the control and stroke node-importance means in `reference_results/resultNEW/node_result.xlsx` to at least six decimal places when supplied with the centrality matrices produced by `compute_window_centrality.m`.
- The merged 5×5-to-4×4 average networks reproduce the four-node matrices displayed in Figure 1.

## Statistical analysis

The source scripts and thesis preprocess each participant across the 30 windows within a posture, then compare groups or postures at the participant level. `matlab/utils/benjamini_hochberg.m` provides the Benjamini–Hochberg adjustment used for ordered p-value vectors.

## Figure reproduction

`python/build_manuscript_figures.py` uses:

- the 6,960 raw MTE matrices for Figure 1;
- `reference_results/resultNEW/node_result.xlsx`, `edge_result.xlsx`, and `GE_result.xlsx` for Figures 2–7;
- `reference_results/classification/delta_results.xlsx` for Figure 8.

The generated figures use vector PDF, 600-dpi PNG, and SVG outputs in `figures/generated/`.

