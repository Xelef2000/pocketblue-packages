"""Independent antenna-border selection using caller-supplied panel topology.

Border numbers are the observed ABI enum, not screen-space calibration values.
No device-specific geometry or learned coefficients are embedded.
"""


def antenna_near_border(axis, antenna, margin, regions, stitched_axis,
                        antenna_regions, flip_axes=(0, 0), swap_axes=0):
    if axis not in (0, 1) or not 0 <= antenna <= 255 or not 0 <= margin <= 255:
        raise ValueError('Unverified axis or byte-valued argument')
    if not 1 <= len(regions) <= 32 or len(flip_axes) != 2:
        raise ValueError('Unbounded topology')
    if any(len(r) != 4 or any(not 0 <= v <= 255 for v in r) for r in regions):
        raise ValueError('Bounds must contain four bytes per region')
    lower, upper = regions[0][axis*2:axis*2+2]
    if axis == 1 and stitched_axis == 1 and antenna > upper and len(regions) >= 2:
        index = antenna_regions[antenna] if antenna < len(antenna_regions) else 255
        if index == 255:
            return False, None  # Stock early-return leaves output enum untouched.
        if not 0 <= index < len(regions):
            raise ValueError('Region lookup outside supplied topology')
        lower, upper = regions[index][2:4]
    # Arithmetic is promoted to int, NOT byte-wrapped at lower+margin/upper-margin.
    near_low = lower <= antenna <= lower + margin
    near_high = upper - margin <= antenna <= upper
    first, second = (near_high, near_low) if flip_axes[axis] else (near_low, near_high)
    logical_axis = axis ^ bool(swap_axes)
    border = logical_axis if first else logical_axis + 2 if second else 4
    return near_low or near_high, border
