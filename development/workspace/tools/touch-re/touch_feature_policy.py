"""Blob feature admission, large-contact defaults and segmentation levels."""
from touch_geometry import f32


def center(position_sum,total,direct=False):
    if direct:
        return tuple(f32(v/total) for v in position_sum)
    inverse=f32(1./total)
    return tuple(f32(v*inverse) for v in position_sum)


def feature_route(strength,area,limit,large,posture_large,posture):
    if strength<f32(.04): return 'weak'
    if area>=limit: return 'overflow'
    if area>=large or (area>=posture_large and posture==1): return 'large'
    return 'normal'


def segmentation_levels(strength,offset,base,forced,bounds,gains):
    if not strength>f32(offset+base) or forced==1:
        return None
    left,top,right,bottom=bounds
    if (right-left+bottom-top+2)&0xffffffff>1250:
        return None
    delta=f32(f32(strength-offset)-base)
    return tuple(f32(base+f32(delta*gain)) for gain in gains)
