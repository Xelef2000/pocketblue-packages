"""Resolve recorded blob-equivalence pairs to minimum representative labels.

This does not decide adjacency or whether two signal peaks should be split.
"""


def resolve_labels(table, pairs, last_index):
    if len(table) != 256 or not -1 <= last_index < 255:
        raise ValueError('Unsupported label-table bounds')
    result = list(table)
    for left, right in pairs:
        old_left, old_right = result[left] or 255, result[right] or 255
        root = min(left, right, old_left, old_right)
        result[left] = result[right] = root
        replaced = {old for old in (old_left, old_right) if root < old}
        if old_left != 255 or old_right != 255:
            for index in range(last_index+1):
                if result[index] in replaced:
                    result[index] = root
    return bytes(result)
