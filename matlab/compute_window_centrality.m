%COMPUTE_WINDOW_CENTRALITY Compute five-node centrality for every MTE window.
%
% Refactored from stroke/pose/code/jiedian1.m. The five-node node order is:
% ECG, ABP, L-MCA, R-MCA, RA.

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
    out_dir = fullfile(repo_root, "outputs", "centrality");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

entries = list_mte_entries(raw_dir);
n = numel(entries);

T1 = zeros(n, 5);
T2 = zeros(n, 5);
T3 = zeros(n, 5);
T4 = zeros(n, 5);
T5 = zeros(n, 5);
T6 = zeros(n, 5);

for k = 1:n
    S = load(entries(k).path);
    A = double(S.outputToStore.reshapedMtx);
    if ~isequal(size(A), [5, 5])
        error("Expected 5x5 matrix in %s", entries(k).path);
    end
    A(A < 0) = 0;
    A(1:6:end) = 0;

    D = digraph(A);
    T1(k, :) = reshape(centrality(D, "betweenness", "Cost", D.Edges.Weight), 1, 5);
    T2(k, :) = reshape(centrality(D, "incloseness", "Cost", D.Edges.Weight), 1, 5);
    T3(k, :) = reshape(centrality(D, "outcloseness", "Cost", D.Edges.Weight), 1, 5);
    T4(k, :) = reshape(centrality(D, "indegree", "Importance", D.Edges.Weight), 1, 5);
    T5(k, :) = reshape(centrality(D, "outdegree", "Importance", D.Edges.Weight), 1, 5);
    T6(k, :) = reshape(centrality(D, "pagerank", "Importance", D.Edges.Weight), 1, 5);
end

save(fullfile(out_dir, "betweenness.mat"), 'T1');
save(fullfile(out_dir, "incloseness.mat"), 'T2');
save(fullfile(out_dir, "outcloseness.mat"), 'T3');
save(fullfile(out_dir, "indegree.mat"), 'T4');
save(fullfile(out_dir, "outdegree.mat"), 'T5');
save(fullfile(out_dir, "pagerank.mat"), 'T6');

order_table = struct2table(struct( ...
    'path', {entries.path}', ...
    'posture', {entries.posture}', ...
    'subject', {entries.subject}', ...
    'window', [entries.window]'));
writetable(order_table, fullfile(out_dir, "window_order.csv"));

fprintf("Computed centrality matrices for %d windows.\n", n);
fprintf("Wrote output to %s\n", out_dir);

