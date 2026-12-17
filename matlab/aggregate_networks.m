%AGGREGATE_NETWORKS Aggregate five-node MTE windows and build four-node networks.
%
% Refactored from HeBin.m. The algorithm is unchanged:
%   1. sum 30 windows per participant-posture;
%   2. average the summed matrices over the relevant participants/postures;
%   3. merge L-MCA and R-MCA with merge_node34 for the four-node network.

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
    out_dir = fullfile(repo_root, "outputs", "network_aggregation");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

entries = list_mte_entries(raw_dir);
if numel(entries) ~= 6960
    error("Expected 6,960 MTE matrices, found %d.", numel(entries));
end

postures = {'sit', 'sta', 'sup', 'tilt'};
posture_labels = {'Sitting', 'Standing', 'Supine', '80-degree tilt'};
subjects = unique({entries.subject}, "stable");
n_subjects = numel(subjects);
if n_subjects ~= 58
    error("Expected 58 participants, found %d.", n_subjects);
end

control_mask = startsWith(subjects, "c");
stroke_mask = startsWith(subjects, "s");
if nnz(control_mask) ~= 26 || nnz(stroke_mask) ~= 32
    error("Expected 26 controls and 32 stroke participants.");
end

[~, subject_idx] = ismember({entries.subject}, subjects);
posture_idx = [entries.posture_num];

sum30 = zeros(5, 5, n_subjects, 4);
window_count = zeros(n_subjects, 4);

for k = 1:numel(entries)
    S = load(entries(k).path);
    if ~isfield(S, "outputToStore") || ~isfield(S.outputToStore, "reshapedMtx")
        error("Missing outputToStore.reshapedMtx in %s", entries(k).path);
    end
    M5 = double(S.outputToStore.reshapedMtx);
    if ~isequal(size(M5), [5, 5])
        error("Expected 5x5 matrix in %s", entries(k).path);
    end
    M5(M5 < 0) = 0;
    M5(1:6:end) = 0;

    s = subject_idx(k);
    p = posture_idx(k);
    sum30(:, :, s, p) = sum30(:, :, s, p) + M5;
    window_count(s, p) = window_count(s, p) + 1;
end

if any(window_count(:) ~= 30)
    error("Every participant-posture cell must contain 30 windows.");
end

avg_control_5 = mean(mean(sum30(:, :, control_mask, :), 4), 3);
avg_stroke_5 = mean(mean(sum30(:, :, stroke_mask, :), 4), 3);
avg_posture_5 = zeros(5, 5, 4);
for p = 1:4
    avg_posture_5(:, :, p) = mean(sum30(:, :, :, p), 3);
end

network_names = {'Control', 'Stroke', 'Sitting', 'Standing', 'Supine', '80-degree tilt'};
matrices_5 = { ...
    avg_control_5, avg_stroke_5, ...
    avg_posture_5(:, :, 1), avg_posture_5(:, :, 2), ...
    avg_posture_5(:, :, 3), avg_posture_5(:, :, 4)};
matrices_4 = cellfun(@merge_node34, matrices_5, 'UniformOutput', false);
avg_control_4 = matrices_4{1};
avg_stroke_4 = matrices_4{2};
avg_posture_4 = cat(3, matrices_4{3}, matrices_4{4}, matrices_4{5}, matrices_4{6});

node_labels_5 = {'ECG', 'ABP', 'L-MCA', 'R-MCA', 'RA'};
node_labels_4 = {'ECG', 'ABP', 'MCA', 'RA'};

write_long_csv(fullfile(out_dir, "network_average_5node_matrices.csv"), ...
    network_names, matrices_5, node_labels_5);
write_long_csv(fullfile(out_dir, "network_average_4node_matrices.csv"), ...
    network_names, matrices_4, node_labels_4);

save(fullfile(out_dir, "network_averages.mat"), ...
    'sum30', 'window_count', 'subjects', 'postures', 'posture_labels', ...
    'avg_control_5', 'avg_stroke_5', 'avg_posture_5', ...
    'avg_control_4', 'avg_stroke_4', 'avg_posture_4');

fprintf("Processed %d matrices for %d participants.\n", numel(entries), n_subjects);
fprintf("Wrote network summaries to %s\n", out_dir);

function write_long_csv(file_path, network_names, matrices, node_labels)
fid = fopen(file_path, "w");
if fid < 0
    error("Cannot open %s for writing.", file_path);
end
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, "Network,TargetRow,SourceColumn,Weight\n");
for n = 1:numel(matrices)
    M = matrices{n};
    for r = 1:size(M, 1)
        for c = 1:size(M, 2)
            fprintf(fid, "%s,%s,%s,%.17g\n", ...
                network_names{n}, node_labels{r}, node_labels{c}, M(r, c));
        end
    end
end
end

