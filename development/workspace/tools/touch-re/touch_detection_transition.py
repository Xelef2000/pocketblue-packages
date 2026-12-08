"""Detection class-transition evidence thresholds and history windows."""
from touch_geometry import f32


def sufficient(target, values, margins, minimum, offset=0., virtual=0.):
    selected = values[target]
    for other in range(4):
        if other != target and f32(selected-values[other]) < f32(virtual+f32(offset+f32(margins[other]))):
            return False
    return selected >= f32(offset+f32(minimum))


def direct(target, current, values, margins, minimum, *, posture, permitted,
           flagged, local_offset, posture_offset, inside):
    if posture == 1 and permitted == 0:
        return False
    special = inside and target == 0 and current == 4
    offset = float(local_offset) if flagged == 1 else 0.
    if flagged == 1 and posture == 1:
        offset = f32(offset+float(posture_offset))
    return sufficient(target, values, margins, 20 if special else minimum, offset, 5. if special else 0.)


def history(target, current, values, margins, minimum, *, count, depth, posture,
            extra_depth, flagged, local_offset, posture_offset, inside):
    if target == current:
        return True
    depth = (depth+(extra_depth if posture == 1 else 0))&255
    if depth > min(count, 10):
        return False
    offset = float(posture_offset if posture == 1 else local_offset) if flagged == 1 else 0.
    virtual = 5. if inside and target == 0 and current == 4 else 0.
    return all(sufficient(target, sample, margins, minimum, offset, virtual) for sample in values[:depth])
