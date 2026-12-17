%COMPUTE_EDGE_STRENGTH_5NODE Pairwise bidirectional MTE strengths.
%
% Refactored from stroke/pose/code/edge1.m. The original five-node pipeline
% computes the 10 unordered pairwise strengths and normalizes each window by
% the total across pairs. This script retains that five-node calculation.

clear; clc;

script_dir = fileparts(mfilename("fullpath"));
repo_root = fileparts(script_dir);
addpath(fullfile(script_dir, "utils"));

raw_dir = getenv("CCP_MTE_RESULT_DIR");
if isempty(raw_dir)
    raw_dir = fullfile(repo_root, "data", "mte_results");
end

out_dir = getenv("CCP_OUTPUT_DIR");
if isempty(out_dir)
    out_dir = fullfile(repo_root, "outputs", "edge_strength");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

entries = list_mte_entries(raw_dir);
n = numel(entries);
pairs = [ ...
    1 2; 1 3; 1 4; 1 5; 2 3; ...
    2 4; 2 5; 3 4; 3 5; 4 5];
pair_names = {'ECG_ABP', 'ECG_LMCA', 'ECG_RMCA', 'ECG_RA', ...
    'ABP_LMCA', 'ABP_RMCA', 'ABP_RA', 'LMCA_RMCA', ...
    'LMCA_RA', 'RMCA_RA'};

T = zeros(n, size(pairs, 1));
for k = 1:n
    S = load(entries(k).path);
    A = double(S.outputToStore.reshapedMtx);
    A(A < 0) = 0;
    A(1:6:end) = 0;
    for e = 1:size(pairs, 1)
        i = pairs(e, 1);
        j = pairs(e, 2);
        T(k, e) = A(i, j) + A(j, i);
    end
end

row_sum = sum(T, 2);
row_sum(row_sum == 0) = NaN;
T_markov_norm = T ./ row_sum;

output_table = array2table(T_markov_norm, 'VariableNames', pair_names);
output_table.posture = {entries.posture}';
output_table.subject = {entries.subject}';
output_table.window = [entries.window]';
writetable(output_table, fullfile(out_dir, "edge_strength_5node_windows.csv"));
save(fullfile(out_dir, "edge_strength_5node.mat"), ...
    'T', 'T_markov_norm', 'pairs', 'pair_names');

fprintf("Computed five-node pairwise edge strengths for %d windows.\n", n);
fprintf("Wrote output to %s\n", out_dir);

