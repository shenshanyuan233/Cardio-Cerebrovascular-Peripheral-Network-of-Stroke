%COMPUTE_GLOBAL_TOPOLOGY_5NODE Global topology for five-node MTE windows.
%
% Refactored from stroke/pose/code/GE.m. Requires Brain Connectivity Toolbox
% functions on the MATLAB path (or CCP_BCT_DIR in the environment).

clear; clc;

script_dir = fileparts(mfilename("fullpath"));
repo_root = fileparts(script_dir);
addpath(fullfile(script_dir, "utils"));

raw_dir = getenv("CCP_MTE_RESULT_DIR");
if isempty(raw_dir)
    raw_dir = fullfile(repo_root, "data", "mte_results");
end

bct_dir = getenv("CCP_BCT_DIR");
if ~isempty(bct_dir)
    addpath(bct_dir);
end
if exist("distance_wei", "file") ~= 2
    error("Brain Connectivity Toolbox is not on the MATLAB path. Set CCP_BCT_DIR.");
end

out_dir = getenv("CCP_OUTPUT_DIR");
if isempty(out_dir)
    out_dir = fullfile(repo_root, "outputs", "global_topology");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

entries = list_mte_entries(raw_dir);
n = numel(entries);

metric_names = { ...
    'charpath_lambda', 'clustering_coef_wd_mean', 'density_dir', ...
    'efficiency_wei_global', 'strength_sum', 'efficiency_wei_local_mean', ...
    'strength_per_edge', 'rich_club_wd_mean', 'community_louvain_modularity'};
T = nan(n, numel(metric_names));
rng(0, "twister");

for k = 1:n
    S = load(entries(k).path);
    A = double(S.outputToStore.reshapedMtx);
    A(A < 0) = 0;
    A(1:6:end) = 0;
    if nnz(A) == 0
        continue;
    end

    B = 1 ./ A;
    D = distance_wei(B);
    C1 = charpath(D, 0, 0);
    C2 = clustering_coef_wd(A);
    C3 = density_dir(A);
    C4 = efficiency_wei(A);
    C5 = strengths_dir(A);
    C6 = efficiency_wei(A, 2);
    C7 = rich_club_wd(A, 18);
    [~, C8] = community_louvain(A);

    edge_count = nnz(A);
    T(k, :) = [ ...
        nanmean(C1), nanmean(C2), nanmean(C3), nanmean(C4), ...
        sum(C5), nanmean(C6), sum(C5) / edge_count, ...
        nanmean(C7), nanmean(C8)];
end

output_table = array2table(T, 'VariableNames', metric_names);
output_table.posture = {entries.posture}';
output_table.subject = {entries.subject}';
output_table.window = [entries.window]';
writetable(output_table, fullfile(out_dir, "global_topology_5node_windows.csv"));
save(fullfile(out_dir, "global_topology_5node.mat"), ...
    'T', 'metric_names');

fprintf("Computed five-node global topology for %d windows.\n", n);
fprintf("Wrote output to %s\n", out_dir);

