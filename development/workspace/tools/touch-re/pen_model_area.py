"""Independent interior/near-edge/edge classification for estimator selection."""
from pen_border import antenna_near_border


def model_area(current, reference, regions, stitched_axis=0, antenna_regions=()):
    """Classify antenna positions, without screen geometry or learned weights.

    `reference` is the second antenna pair provided by the caller; its temporal
    meaning is deliberately not assumed. Enum: interior=0, near=1, edge=2.
    """
    if any(len(pair) != 2 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in pair)
           for pair in (current, reference)):
        raise ValueError('Expected byte-valued antenna pairs')

    def near(pair, margin):
        return any(antenna_near_border(axis, pair[axis], margin, regions,
                                      stitched_axis, antenna_regions)[0]
                   for axis in (0, 1))

    if near(current, 0):
        return 2
    if near(current, 1) or (near(reference, 1) and near(current, 3)):
        return 1
    return 0


def near_edge_model(current, reference, regions, stitched_axis=0,
                    antenna_regions=(), flip_axes=(0, 0), swap_axes=0):
    """Select one edge, preferring axis0 current/reference before axis1.

    Returns (model enum, border enum). No matching edge leaves border4 and
    selects model2; that default must not be mistaken for a detected edge.
    """
    if any(len(pair) != 2 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in pair)
           for pair in (current, reference)):
        raise ValueError('Expected byte-valued antenna pairs')
    border = 4
    for axis, pair in ((0, current), (0, reference), (1, current), (1, reference)):
        near, value = antenna_near_border(axis, pair[axis], 1, regions,
                                         stitched_axis, antenna_regions, flip_axes, swap_axes)
        if near:
            border = value
            break
    return (3 if border in (1, 3) else 2), border
