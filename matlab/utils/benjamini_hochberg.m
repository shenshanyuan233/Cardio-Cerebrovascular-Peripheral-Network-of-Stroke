function p_adj = benjamini_hochberg(p_values)
%BENJAMINI_HOCHBERG Benjamini-Hochberg FDR-adjusted p values.

p_values = double(p_values(:));
p_adj = nan(size(p_values));
valid = find(isfinite(p_values));
if isempty(valid)
    return;
end

[sorted_p, order] = sort(p_values(valid), 'ascend');
m = numel(valid);
adjusted = sorted_p .* m ./ (1:m)';
for k = m-1:-1:1
    adjusted(k) = min(adjusted(k), adjusted(k+1));
end
p_adj(valid(order)) = min(adjusted, 1);
end

