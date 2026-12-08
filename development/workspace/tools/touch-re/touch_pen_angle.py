"""Pen-relative angle with explicit binary32 stages and panel orientation."""
import math
from touch_detection_proximity import f32
from touch_detection_palm_map import unsigned_coordinate


def relative_angle(x,y,px,py,flip_x,flip_y,special):
    dy,dx=f32(y-py),f32(x-px)
    ratio=(math.nan if dy==0 else math.copysign(math.inf,dy*math.copysign(1.,dx))) if dx==0 else f32(dy/dx)
    angle=unsigned_coordinate(f32(f32(math.atan(ratio))*f32(57.29578)))
    if angle>=0x80000000:angle-=0x100000000
    right,below=x>px,y>py
    if special and flip_x and flip_y:flip_x=False
    if not flip_x and not flip_y:return (360-angle if below else -angle) if right else 180-angle
    if not flip_x:return (angle if below else 360+angle) if right else 180+angle
    if not flip_y:return 180+angle if right else (360+angle if below else angle)
    return 180-angle if right else (-angle if below else 360-angle)
