"""Deterministic bounded Hungarian solver matching stock traversal/workspace order."""


def solve_assignment(matrix):
    n = len(matrix)
    if n > 48 or any(len(row) != n for row in matrix):
        raise ValueError('Expected a square matrix of at most 48 rows')
    if any(type(v) is not int or not 0 <= v <= 1000 for row in matrix for v in row):
        raise ValueError('Expected stock initializer costs in [0, 1000]')
    cost = [row[:] for row in matrix]
    match, forest, slack_row = [0]*n, [0]*n, [0]*n
    column, parent = [255]*n, [255]*n
    row_dual, col_dual, slack = [0]*n, [0]*n, [32767]*n
    augmentations = 0
    if not n:
        return dict(cost=cost, match=match, forest=forest, slack_row=slack_row,
                    column=column, parent=parent, row_dual=row_dual,
                    col_dual=col_dual, slack=slack, augmentations=0)
    for j in range(n):
        minimum = min(cost[i][j] for i in range(n))
        for i in range(n):
            cost[i][j] -= minimum
    size = 0
    for i in range(n):
        row_dual[i] = min(cost[i])
        for j in range(n):
            if cost[i][j] == row_dual[i] and column[j] == 255:
                match[i], column[j] = j, i
                break
        else:
            match[i] = 255
            forest[size] = i
            size += 1
    remaining = size
    while remaining:
        scan = 0
        found = None
        while found is None:
            while scan < size and found is None:
                i = forest[scan]
                for j in range(n):
                    if slack[j] == 0:
                        continue
                    reduced = cost[i][j]-row_dual[i]+col_dual[j]
                    if reduced >= slack[j]:
                        continue
                    if reduced == 0:
                        if column[j] == 255:
                            found = i, j
                            break
                        slack[j] = 0
                        parent[j] = i
                        forest[size] = column[j]
                        size += 1
                    else:
                        slack[j], slack_row[j] = reduced, i
                scan += 1
            if found is not None:
                break
            delta = min(v for v in slack if v != 0)
            for k in range(size):
                row_dual[forest[k]] += delta
            scan = size
            for j in range(n):
                if slack[j] == 0:
                    col_dual[j] += delta
                    continue
                slack[j] -= delta
                if slack[j] != 0:
                    continue
                i = slack_row[j]
                if column[j] != 255:
                    parent[j] = i
                    forest[size] = column[j]
                    size += 1
                    continue
                # Stock updates remaining covered columns before augmenting.
                for k in range(j+1, n):
                    if slack[k] == 0:
                        col_dual[k] += delta
                found = i, j
                break
        i, j = found
        while True:
            old = match[i]
            match[i], column[j] = j, i
            if old == 255:
                break
            i, j = parent[old], old
        augmentations += 1
        remaining -= 1
        if remaining:
            parent[:] = [255]*n
            slack[:] = [32767]*n
            size = 0
            for i in range(n):
                if match[i] == 255:
                    forest[size] = i
                    size += 1
    for i in range(n):
        for j in range(n):
            cost[i][j] = cost[i][j]-row_dual[i]+col_dual[j]
            if cost[i][j] < 0:
                raise ValueError('Negative final reduced cost')
        if cost[i][match[i]] != 0:
            raise ValueError('Nonzero assigned reduced cost')
    return dict(cost=cost, match=match, forest=forest, slack_row=slack_row,
                column=column, parent=parent, row_dual=row_dual,
                col_dual=col_dual, slack=slack, augmentations=augmentations)
