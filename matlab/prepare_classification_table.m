%PREPARE_CLASSIFICATION_TABLE Append binary group labels to feature data.
%
% Refactored from classification/code/test.m. The input may be a MAT file
% containing a table named "features" or a CSV/XLSX table. The original
% 6,960-row table has 3,120 control windows followed by 3,840 stroke windows
% (58 participants x 4 postures x 30 windows).

clear; clc;

script_dir = fileparts(mfilename("fullpath"));
repo_root = fileparts(script_dir);

input_path = getenv("CCP_CLASSIFICATION_INPUT");
if isempty(input_path)
    error("Set CCP_CLASSIFICATION_INPUT to the feature table (MAT, CSV, or XLSX).");
end

out_dir = getenv("CCP_OUTPUT_DIR");
if isempty(out_dir)
    out_dir = fullfile(repo_root, "outputs", "classification");
end
if ~exist(out_dir, "dir")
    mkdir(out_dir);
end

[~, ~, ext] = fileparts(input_path);
switch lower(ext)
    case '.mat'
        S = load(input_path);
        if isfield(S, "features")
            features = S.features;
        else
            error("MAT file must contain a table variable named features.");
        end
    case '.csv'
        features = readtable(input_path);
    case {'.xlsx', '.xls'}
        features = readtable(input_path);
    otherwise
        error("Unsupported input extension: %s", ext);
end

if ~istable(features)
    error("Input feature data must be a table.");
end

% The original project grouped all-posture rows as control then stroke and
% coded them as 1 and 2. If explicit group labels are already supplied,
% do not overwrite them.
if any(strcmp(features.Properties.VariableNames, "Group"))
    warning("A Group variable already exists; existing labels are retained.");
else
    n_rows = height(features);
    control_rows = round(n_rows * 26 / 58);
    default_control_rows = str2double(getenv("CCP_CONTROL_ROWS"));
    if isfinite(default_control_rows) && default_control_rows >= 1
        control_rows = default_control_rows;
    end
    if control_rows >= n_rows
        error("Control row count must be smaller than the table height.");
    end
    features.Group = [ ...
        ones(control_rows, 1); ...
        repmat(2, n_rows - control_rows, 1)]; %#ok<AGROW>
end

writetable(features, fullfile(out_dir, "classification_features_labeled.csv"));
save(fullfile(out_dir, "classification_features_labeled.mat"), 'features');

fprintf("Wrote labeled classification table to %s\n", out_dir);

