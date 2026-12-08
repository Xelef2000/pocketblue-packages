"""Orientation-dependent pen border rejection policy."""
from touch_detection_proximity import f32


def reject(x,y,flip_x,flip_y,width,height,bounds,orientation,side):
    if flip_x:x=f32((width-1)-x)
    if flip_y:y=f32((height-1)-y)
    xmin,xmax,ymin,ymax=bounds
    index=(16 if side else 0)+{90:4,180:8,270:12}.get(orientation,0)
    if x>xmax:index|=1
    elif x<xmin:pass
    elif y>ymax:index|=3
    elif y<ymin:index|=2
    else:return False
    return bool((0xa56a56a9>>index)&1)
