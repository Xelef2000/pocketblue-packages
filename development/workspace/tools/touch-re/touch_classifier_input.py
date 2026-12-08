"""Assemble ten numeric classifier features and byte-valued ignore masks."""
from touch_geometry import f32


def classifier_input(count, categorical, continuous, base_masks, mode_masks, mode):
    if (len(categorical) != 6 or len(continuous) != 3 or
            len(base_masks) != 10 or len(mode_masks) != 10):
        raise ValueError('Invalid feature/mask shape')
    if not 0 <= count <= 65535 or any(not 0 <= b <= 255 for b in
                                    (*categorical, *base_masks, *mode_masks, mode)):
        raise ValueError('Invalid integer feature/mask')
    features = [float(count), *(float(categorical[i]) for i in (1, 3, 5, 0, 2, 4)),
                *(f32(v) for v in continuous)]
    masks = [base | (extra & mode) for base, extra in zip(base_masks, mode_masks)]
    if features[9] == 100.:
        masks[9] = 1
    return features, masks
