function entries = list_mte_entries(raw_dir)
%LIST_MTE_ENTRIES Parse and naturally order per-window MTE result files.
%
% The full manuscript dataset contains 58 participants x 4 postures x
% 30 windows = 6,960 files. Both filename orders are supported:
%   binnue_MultivAnalysis_a_<posture>_<subject>_<window>.mat
%   binnue_MultivAnalysis_a_<subject>_<posture>_<window>.mat

if ~exist(raw_dir, "dir")
    error("MTE result directory does not exist: %s", raw_dir);
end

files = dir(fullfile(raw_dir, "binnue_MultivAnalysis_a_*.mat"));

entries = struct( ...
    "path", {}, ...
    "posture", {}, ...
    "posture_num", {}, ...
    "subject", {}, ...
    "subject_num", {}, ...
    "is_stroke", {}, ...
    "window", {});

for k = 1:numel(files)
    name = files(k).name;
    tok = regexp(name, ...
        "^binnue_MultivAnalysis_a_(sit|sta|sup|tilt)_([cs])(\d+)_(\d+)\.mat$", ...
        "tokens", "once");
    if ~isempty(tok)
        posture = tok{1};
        group_code = tok{2};
        subject_num = str2double(tok{3});
        window_num = str2double(tok{4});
    else
        tok = regexp(name, ...
            "^binnue_MultivAnalysis_a_([cs])(\d+)_(sit|sta|sup|tilt)_(\d+)\.mat$", ...
            "tokens", "once");
        if isempty(tok)
            warning("Skipping unrecognized filename: %s", name);
            continue;
        end
        group_code = tok{1};
        subject_num = str2double(tok{2});
        posture = tok{3};
        window_num = str2double(tok{4});
    end

    idx = numel(entries) + 1;
    entries(idx).path = fullfile(files(k).folder, name);
    entries(idx).posture = char(posture);
    switch posture
        case "sit"
            entries(idx).posture_num = 1;
        case "sta"
            entries(idx).posture_num = 2;
        case "sup"
            entries(idx).posture_num = 3;
        case "tilt"
            entries(idx).posture_num = 4;
        otherwise
            error("Unknown posture: %s", posture);
    end
    entries(idx).subject = char(sprintf('%s%d', group_code, subject_num));
    entries(idx).subject_num = subject_num;
    entries(idx).is_stroke = double(group_code == "s");
    entries(idx).window = window_num;
end

if isempty(entries)
    error("No MTE result files were found in %s", raw_dir);
end

sort_key = [ ...
    [entries.posture_num]', ...
    [entries.is_stroke]', ...
    [entries.subject_num]', ...
    [entries.window]', ...
    (1:numel(entries))'];
[~, order] = sortrows(sort_key);
entries = entries(order);
end

