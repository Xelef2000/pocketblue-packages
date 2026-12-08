"""Classification admission, evidence adjustment and stable candidate selection."""
from touch_geometry import f32


def eligible(single_cell, age, strength):
    return single_cell != 1 or (age >= 6 and strength >= f32(.15))


def ready(flagged, age, delay, evidence):
    return flagged != 1 or age > delay or evidence >= 10.


def nearby(position, other, limit):
    x,y=(f32(a-b) for a,b in zip(position,other))
    return f32(f32(x*x)+f32(y*y)) <= float(limit)


def adjust(values, offsets):
    return tuple(f32(value-float(offset)) for value,offset in zip(values,offsets))


def strongest(values):
    best=0
    for i in range(1,4):
        if values[i] > values[best]:
            best=i
    return best
