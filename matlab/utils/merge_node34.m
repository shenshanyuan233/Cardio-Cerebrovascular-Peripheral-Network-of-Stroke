function M4 = merge_node34(M5)
%MERGE_NODE34 Merge L-MCA (3) and R-MCA (4) into one MCA node.
%
% M5(i,j) represents directed information transfer from j to i.
% The new MCA entry is the arithmetic mean of the corresponding 2x2 block.

if ~isequal(size(M5), [5, 5])
    error("Expected a 5x5 MTE matrix, got %dx%d.", size(M5, 1), size(M5, 2));
end

groups = {1, 2, [3 4], 5};
M4 = zeros(4, 4);
for i = 1:4
    for j = 1:4
        block = M5(groups{i}, groups{j});
        M4(i, j) = mean(block(:));
    end
end
end

