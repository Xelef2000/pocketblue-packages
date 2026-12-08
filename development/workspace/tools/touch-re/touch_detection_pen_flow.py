"""Pen learning histogram bin selection, including signed-halfword wrap."""
from touch_detection_proximity import f32


def signed16(value):
    return ((value+32768)&65535)-32768


def histogram_bin(angle,valid,distance,learned):
    if angle==65535 or not valid or distance<75 or distance==400:return None
    delta=signed16(angle//100-learned)
    if delta<0:delta=signed16(delta+360)
    quadrant=int(f32(delta/90.))
    if not 0<=quadrant<4:return None
    band=0 if distance<141 else 1 if distance<236 else 2 if distance<346 else 3 if distance<=360 else None
    return None if band is None else 0xb76c+band*16+quadrant*4
