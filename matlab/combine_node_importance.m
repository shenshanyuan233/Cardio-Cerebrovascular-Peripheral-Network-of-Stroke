%COMBINE_NODE_IMPORTANCE Build node importance and group/posture summaries.
%
% Refactored from stroke/pose/code/node.m and
% stroke/pose/code/code_combine_position/node.m.
%
% Each centrality metric is first reduced to four columns by averaging
% L-MCA and R-MCA, normalized across nodes in each window, and then combined
% as:
%   ((in closeness + out closeness)/2
%    + (in strength + out strength)/2
%    + PageRank) / 3

clear; clc;

script_dir = fileparts(mfilename("fullpath"));
repo_root = fileparts(script_dir);
addpath(fullfile(script_dir, "utils"));

raw_dir = getenv("CCP_MTE_RESULT_DIR");
if isempty(raw_dir)
    raw_dir = fullfile(repo_root, "data", "mte_results");
end

centrality_dir = getenv("CCP_CENTRALITY_DIR");
if isempty(centrality_dir)
    centrality_dir = fullfile(repo_root, "outputs", "centrality");
end

out_dir = getenv("CCP_OUTPUT_DIR");
if isempty(out_dir)
    out_dir = fullfile(repo_root, "outputs", "node_importance");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

entries = list_mte_entries(raw_dir);
n = numel(entries);

S2 = load(fullfile(centrality_dir, "incloseness.mat"), "T2");
S3 = load(fullfile(centrality_dir, "outcloseness.mat"), "T3");
S4 = load(fullfile(centrality_dir, "indegree.mat"), "T4");
S5 = load(fullfile(centrality_dir, "outdegree.mat"), "T5");
S6 = load(fullfile(centrality_dir, "pagerank.mat"), "T6");

metrics_4 = cell(1, 5);
raw_metrics = {S2.T2, S3.T3, S4.T4, S5.T5, S6.T6};
for c = 1:numel(raw_metrics)
    X = double(raw_metrics{c});
    if ~isequal(size(X), [n, 5])
        error("Centrality matrix %d has unexpected size.", c);
    end
    X4 = [X(:, 1), X(:, 2), mean(X(:, 3:4), 2), X(:, 5)];
    metrics_4{c} = row_normalize(X4);
end

node_importance = ( ...
    (metrics_4{1} + metrics_4{2}) / 2 + ...
    (metrics_4{3} + metrics_4{4}) / 2 + ...
    metrics_4{5}) / 3;

subjects = unique({entries.subject}, 'stable');
[~, subject_idx] = ismember({entries.subject}, subjects);
posture_idx = [entries.posture_num];
control_mask = startsWith(subjects, 'c');
stroke_mask = startsWith(subjects, 's');

subject_node_all = nan(numel(subjects), 4);
subject_node_by_posture = nan(numel(subjects), 4, 4);
for s = 1:numel(subjects)
    subject_node_all(s, :) = mean(node_importance(subject_idx == s, :), 1);
    for p = 1:4
        mask = (subject_idx == s) & (posture_idx == p);
        subject_node_by_posture(s, p, :) = mean(node_importance(mask, :), 1);
    end
end

node_names = {'ECG', 'ABP', 'MCA', 'RA'};
summary_rows = {};
for j = 1:4
    control_values = subject_node_all(control_mask, j);
    stroke_values = subject_node_all(stroke_mask, j);
    p_two_sided = ranksum(control_values, stroke_values, 'tail', 'both');
    summary_rows(end+1, :) = { ... %#ok<AGROW>
        node_names(j), ...
        mean(control_values), std(control_values), ...
        mean(stroke_values), std(stroke_values), ...
        p_two_sided};
end
summary = cell2table(summary_rows, 'VariableNames', { ...
    'Node', 'Control_Mean', 'Control_SD', 'Stroke_Mean', 'Stroke_SD', ...
    'p_two_sided'});
summary.p_FDR = benjamini_hochberg(summary.p_two_sided);

writetable(summary, fullfile(out_dir, "node_importance_group_summary.csv"));

posture_names = {'Sitting', 'Standing', 'Supine', '80-degree tilt'};
posture_rows = {};
for p = 1:4
    for j = 1:4
        ctrl = subject_node_by_posture(control_mask, p, j);
        strk = subject_node_by_posture(stroke_mask, p, j);
        posture_rows(end+1, :) = { ... %#ok<AGROW>
            posture_names(p), node_names(j), ...
            mean(ctrl), std(ctrl), mean(strk), std(strk)};
    end
end
posture_summary = cell2table(posture_rows, 'VariableNames', { ...
    'Posture', 'Node', 'Control_Mean', 'Control_SD', ...
    'Stroke_Mean', 'Stroke_SD'});
writetable(posture_summary, fullfile(out_dir, "node_importance_by_posture.csv"));

save(fullfile(out_dir, "node_importance.mat"), ...
    'node_importance', 'subject_node_all', 'subject_node_by_posture', ...
    'subjects', 'node_names', 'summary', 'posture_summary');

fprintf("Control node importance: %.9f %.9f %.9f %.9f\n", ...
    summary.Control_Mean(1), summary.Control_Mean(2), ...
    summary.Control_Mean(3), summary.Control_Mean(4));
fprintf("Stroke node importance:  %.9f %.9f %.9f %.9f\n", ...
    summary.Stroke_Mean(1), summary.Stroke_Mean(2), ...
    summary.Stroke_Mean(3), summary.Stroke_Mean(4));

function X = row_normalize(X)
row_sum = sum(X, 2);
row_sum(row_sum == 0) = NaN;
X = X ./ row_sum;
end

