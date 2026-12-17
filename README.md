# Cardio–Cerebrovascular–Peripheral Network of Stroke

Analysis code for the manuscript **“Cardio–Cerebrovascular–Peripheral Network of Stroke”**.

The study performs a cross-sectional secondary analysis of the public Cerebral Vasoregulation in Elderly with Stroke (CVES) dataset. Multivariate transfer entropy (MTE) is used to build four-node directed physiological networks from ECG, ABP, MCA, and RA for 32 participants with ischemic stroke and 26 controls across sitting, standing, supine, and 80° head-up tilt postures.

## Repository contents

| Path | Purpose |
| --- | --- |
| `matlab/aggregate_networks.m` | Aggregate the 6,960 per-window 5×5 MTE matrices, average by group and posture, and merge L-MCA/R-MCA into the four-node MCA network. |
| `matlab/compute_window_centrality.m` | Compute weighted in/out closeness, in/out strength, and PageRank for each 10-s five-node window. |
| `matlab/combine_node_importance.m` | Normalize and combine the centrality components, retain separate L-MCA/R-MCA or merge them into MCA, and write participant-level summaries. |
| `matlab/compute_edge_strength_5node.m` | Compute pairwise bidirectional MTE strengths before the L-MCA/R-MCA combination. |
| `matlab/compute_global_topology_5node.m` | Compute the graph measures used by the original analysis with the Brain Connectivity Toolbox. |
| `matlab/compute_five_node_metrics.m` | Reproduce the additional five-node analyses: group/posture averages, node importance, bidirectional edge strength, global topology, and BH-FDR summaries. |
| `matlab/prepare_classification_table.m` | Add binary group labels to a precomputed classification feature table. |
| `python/build_manuscript_figures.py` | Rebuild Figures 1–8 from the supplied reference result tables and, when available, the 6,960 raw MTE matrices. |
| `python/cves_source_conversion_reference.ipynb` | Unmodified auxiliary CVES source-file conversion notebook from the project materials. |
| `reference_results/` | Small aggregate result tables and audited average networks used as inputs for the figure-building script. These contain group/posture summaries only, not participant-level raw signals. |
| `docs/code_inventory.md` | Mapping of project source files to the manuscript analysis and excluded prototype code. |
| `docs/reproducibility.md` | Input layout, environment, and validation notes. |
| `THIRD_PARTY_NOTICES.md` | External software dependencies and redistribution notes. |

## Data required for the MATLAB scripts

The public dataset is available from PhysioNet:

<https://doi.org/10.13026/C2DW96>

The MATLAB scripts expect the per-window MTE result files produced by the external MuTE toolbox:

```text
data/mte_results/binnue_MultivAnalysis_a_<posture>_<group><subject>_<window>.mat
```

where:

- `<posture>` is `sit`, `sta`, `sup`, or `tilt`;
- `<group>` is `c` (control) or `s` (stroke);
- `<window>` is `1`–`30`;
- each file contains `outputToStore.reshapedMtx` as a 5×5 matrix.

The complete dataset used in the manuscript contains 58 participants × 4 postures × 30 windows = 6,960 matrices. The scripts also accept the older filename ordering `<group><subject>_<posture>`.

Raw physiological recordings and the 6,960 individual MTE matrices are not stored in this repository. Set `CCP_MTE_RESULT_DIR` to their location before running the MATLAB scripts:

```powershell
$env:CCP_MTE_RESULT_DIR = "D:\path\to\mte_results"
$env:CCP_OUTPUT_DIR = "D:\path\to\outputs"
```

## MATLAB requirements

- MATLAB R2019a or later
- MATLAB Statistics and Machine Learning Toolbox functions used by the original scripts (`ranksum`, `signrank`, `friedman`, `mafdr`, etc.)
- Brain Connectivity Toolbox 2019_03_03 for the global-topology functions

Add the Brain Connectivity Toolbox to the MATLAB path, or set:

```powershell
$env:CCP_BCT_DIR = "D:\path\to\2019_03_03_BCT"
```

Run the main scripts from MATLAB:

```matlab
cd("path/to/repository/matlab")
aggregate_networks
compute_window_centrality
combine_node_importance
```

`compute_edge_strength_5node` and `compute_global_topology_5node` require `CCP_MTE_RESULT_DIR` and, for the latter, `CCP_BCT_DIR`.

## Python figure generation

Install the Python dependencies and run:

```powershell
python -m pip install -r requirements.txt
$env:CCP_MTE_RESULT_DIR = "D:\path\to\mte_results"
python python\build_manuscript_figures.py
```

Figures are written to `figures/generated/`. Audit CSVs and JSON files are written to `reference_outputs/`.

## Software and licensing

The multivariate transfer entropy matrices were generated with the external MuTE toolbox. The original project materials do not include a separate license file for the authors' code. No license granting reuse is added by this repository; reuse of the authors' code requires permission from the authors. Brain Connectivity Toolbox and MuTE remain subject to their own terms. See `THIRD_PARTY_NOTICES.md`.

