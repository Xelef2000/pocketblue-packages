"""Report-space aspect conversion, offset/rotation and border cropping."""
import math
import operator
from touch_geometry import f32


def arithmetic(operation,a,b):
    if math.isnan(a):return a
    if math.isnan(b):return b
    result=operation(a,b)
    if math.isnan(result):return math.nan
    try:return f32(result)
    except OverflowError:return math.copysign(math.inf,result)


def add(a,b):return arithmetic(operator.add,a,b)
def sub(a,b):return arithmetic(operator.sub,a,b)
def mul(a,b):return arithmetic(operator.mul,a,b)


def aspect(x,y,scales,origins,lengths,enabled):
    if not enabled:return x,y,False
    if enabled&1:x=mul(sub(x,origins[0]),scales[0])
    if enabled&2:y=mul(sub(y,origins[1]),scales[1])
    rejected=x<0 or x>lengths[0] or y<0 or y>lengths[1]
    return (f32(9999.9),f32(9999.9),True) if rejected else (x,y,False)


def offset_rotation(x,y,offsets,sine,cosine,rotate,offset):
    if offset==1:x,y=sub(x,offsets[0]),sub(y,offsets[1])
    if rotate==1:return add(mul(x,cosine),mul(y,sine)),sub(mul(y,cosine),mul(x,sine))
    return x,y


def crop(x,y,lengths,thresholds,allowance,enabled,prior,single):
    boundary=4;distance=-1.
    if x<0:boundary,distance,x=0,-x,0.
    elif x>lengths[0]:boundary,distance,x=2,sub(x,lengths[0]),lengths[0]
    if y<0:boundary,distance,y=1,-y,0.
    elif y>lengths[1]:boundary,distance,y=3,sub(y,lengths[1]),lengths[1]
    rejected=enabled==1 and single==0 and boundary!=4 and distance>sub(thresholds[boundary],allowance if prior==1 else 0.)
    return x,y,not rejected,boundary
