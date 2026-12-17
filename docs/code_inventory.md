# Code inventory

This file records which files in `相关文件` belong to the current stroke network manuscript and why other scripts were excluded.

## Included and refactored for this repository

| Original file | Repository implementation | Role in the manuscript |
| --- | --- | --- |
| `HeBin.m` | `matlab/aggregate_networks.m` | Sums 30 windows per participant–posture, computes group/posture-average 5×5 matrices, and applies `mergeNode34` to obtain the four-node network. |
| `stroke/pose/code/jiedian1.m` | `matlab/compute_window_centrality.m` | Computes weighted in/out closeness, in/out strength, and PageRank for each 5-node window. |
| `stroke/pose/code/node.m`; `stroke/pose/code/code_combine_position/node.m` | `matlab/combine_node_importance.m` | Normalizes the five centrality components, merges L-MCA/R-MCA when forming the four-node MCA node, and aggregates participant-level node importance. |
| `stroke/pose/code/edge1.m` | `matlab/compute_edge_strength_5node.m` | Computes pairwise bidirectional MTE strengths for the 10 unordered node pairs before the L-MCA/R-MCA combination. |
| `stroke/pose/code/GE.m` | `matlab/compute_global_topology_5node.m` | Computes global network measures with Brain Connectivity Toolbox functions. |
| `classification/code/test.m` | `matlab/prepare_classification_table.m` | Appends binary group labels to the precomputed classification feature table. |
| `相关文件/convert-final.ipynb` | `python/cves_source_conversion_reference.ipynb` | Auxiliary conversion of the original CVES source files; retained as an unmodified reference notebook. |
| `HeBin.m`; `stroke/pose/code/node/*.mat`; `stroke/pose/code/GE.m`; BCT | `matlab/compute_five_node_metrics.m` | Reproduces the five-node supplementary analysis while keeping L-MCA and R-MCA separate. |

The refactored MATLAB files replace hard-coded absolute paths with environment variables and consistent file ordering. The mathematical operations are unchanged.

In the auxiliary notebook, the sit--stand conversion appears in the early LabVIEW/DAT cells, the 80-degree head-up-tilt conversion in the `S####B.dat` section, and the TCD conversion in the `XL0`/`XL1` section. The notebook was created for the full CVES source archive and therefore also contains conversion cells for unrelated CVES modalities.

## Excluded from the submission code repository

| Original path | Reason |
| --- | --- |
| `stroke/pose/tuopu1.m`, `stroke/pose/tuopu2.m`, `stroke/tuopu1.m`, `stroke/tuopu2.m` | Earlier gait/ground-reaction-force analysis with 18-node data and row ranges unrelated to the 58-participant stroke network. |
| `stroke/test1_topology_result/` | Prototype analysis using a different 18-channel setup and earlier row partitions. |
| `stroke/test2_topology_result/` | Earlier gait/subject prototype analysis with unrelated metadata fields. |
| `stroke/pose/code/edge.m` | Earlier three-part edge definition not used for the six pairwise edges in the current manuscript. |
| `stroke/code_combine_sc/` | Earlier combined-group prototype analysis with superseded row ranges and edge definitions. |
| `相关文件/rdsamp.m` | Third-party PhysioNet WFDB wrapper. Obtain it from the official WFDB distribution. |
| `stroke/pose/code/2019_03_03_BCT/` | Third-party Brain Connectivity Toolbox. Obtain it from the official distribution. |
| `stroke/sort_nat.m` | Third-party natural-sort helper. The repository scripts sort parsed numeric keys directly. |
| `classification/code/ClassificationLearnerSession.mat` | Large MATLAB GUI session file; model training was performed with the Classification Learner app and the aggregate results are supplied under `reference_results/`. |
| `相关文件/abc.m` | Empty file. |
| Meeting notes, papers, slide decks, images, CSV/XLSX feature matrices, raw `.mat` outputs, and temporary files | Not source code; excluded to avoid distributing raw study data or unrelated material. |

## Missing components in the original `相关文件` folder

The original folder contains the outputs of the external MuTE toolbox and the downstream MATLAB analysis scripts, but it does not contain the MuTE implementation itself or an exported script for the MATLAB Classification Learner model training. Those components are therefore not reconstructed or invented in this repository.

