"""Signed-halfword angular sectors for pen-driven palm rejection."""
from touch_detection_pen_flow import signed16


def sector(angle,valid,orientation,side,offsets):
    left_side,right_side,left_other,right_other,fallback_start,fallback_end=offsets
    if angle!=65535 and valid:
        low=signed16(angle//100-(left_side if side else left_other))
        if low<0:low=signed16(low+360)
        high=signed16(angle//100+(right_side if side else right_other))
    else:
        heading=orientation if side else (0 if orientation+90==360 else orientation+90)
        low=signed16(heading+fallback_start)
        if low>=360:low=signed16(low-360)
        high=signed16(heading+fallback_end)
    if high>=360:high=signed16(high-360)
    return low,high


def contains(low,high,angle,learned,adjust):
    if adjust==1 and learned and abs(learned+low if learned<0 else learned-high)>10:
        def remainder(value):
            value=signed16(value)
            return value-(abs(value)//360)*(-360 if value<0 else 360)
        low,high=remainder(low-learned),remainder(high-learned)
    angle=signed16(angle)
    width=signed16(high-low+(360 if low>high else 0))
    relative=signed16(angle-low+(360 if low>angle else 0))
    return relative<=width
