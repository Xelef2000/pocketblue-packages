"""Independent coarse/fine combination for finite caller-provided positions.

Model predictions and near-border classifications are inputs, not implemented
here. Returns (output_xy, updated_candidate_xy); these can intentionally differ.
"""
import math


def combine_position(model, previous, candidate, coarse, border_centres,
                     selected_border, flip_axes=(0, 0), swap_axes=0,
                     near_borders=((False, None), (False, None))):
    if not 0 <= model <= 0xffffffff:
        raise ValueError('Model enum must fit uint32')
    if any(len(pair) != 2 for pair in (previous, candidate, coarse, border_centres, flip_axes, near_borders)):
        raise ValueError('Expected pairs')
    if any(not math.isfinite(v) or abs(v) > 1e6 for pair in (previous, candidate, coarse, border_centres) for v in pair):
        raise ValueError('Unbounded position input')
    if not 0 <= swap_axes <= 255 or any(not 0 <= v <= 255 for v in flip_axes):
        raise ValueError('Flags must fit bytes')
    primary = int(bool(swap_axes))
    secondary = 1 - primary
    expected_borders = [3, 2] if swap_axes else [2, 3]
    if flip_axes[0]:
        expected_borders[0] = swap_axes
    if flip_axes[1]:
        expected_borders[1] = swap_axes ^ 1
    row = list(candidate)
    x, y = previous
    if model == 0:
        x = row[primary] = coarse[primary] + row[primary]
        y = row[secondary] = coarse[secondary] + row[secondary]
    elif model == 2:
        y = row[secondary] = coarse[secondary] + row[secondary]
        x = row[primary] = coarse[primary] + (-x if selected_border == expected_borders[primary] else row[primary])
    elif model == 3:
        x = row[primary] = coarse[primary] + row[primary]
        y = row[secondary] = coarse[secondary] + (-y if selected_border == expected_borders[secondary] else row[secondary])
    elif model == 4:
        values = [x, y]
        for out_axis, axis in enumerate((primary, secondary)):
            near, border = near_borders[axis]
            if near:
                if border == expected_borders[axis]:
                    values[out_axis] = border_centres[axis] - row[axis]
                    # Subtractive edge correction deliberately leaves row intact.
                else:
                    values[out_axis] = row[axis] = border_centres[axis] + row[axis]
        x, y = values
    return ((y, x) if swap_axes else (x, y)), tuple(row)
