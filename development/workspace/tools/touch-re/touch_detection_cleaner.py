"""Uncertain-contact history evidence and later forced-palm overrides."""
import math
from touch_geometry import f32


def divide(a, b):
    if b == 0:
        return math.nan if a == 0 else math.copysign(math.inf, a)
    return f32(a/b)


def candidate(s):
    if s['kind'] != 4:
        return False, 'kind'
    extra = s['posture_extra'] if s['posture'] == 1 else 0
    if not ((s['min_age']+extra)&255) <= s['age'] <= ((s['max_age']+extra)&255):
        return False, 'age'
    samples = s['history'][1:min(s['age'], 10)]
    sums = [0., 0., 0.]
    missing = 0
    for sample in samples:
        triple = sample[1:4]
        if triple == (-9999., -9999., -9999.):
            missing += 1
        else:
            for i, value in enumerate(triple):
                sums[i] = f32(sums[i]+value)
    denominator = min(s['age'], 10)-1-missing
    background, evidence, other = [divide(v, denominator) for v in sums]
    if not evidence >= s['evidence_threshold']:
        return False, 'evidence'
    if not other < evidence:
        return False, 'other-class'
    if s['frame_flag']:
        dx, dy = (f32(a-b) for a,b in zip(s['frame_position'], s['position']))
        if f32(f32(dx*dx)+f32(dy*dy)) <= s['distance_limit']:
            return False, 'proximity'
    threshold = s['contrast_threshold']
    if divide(s['peak_sum'], float(s['age'])) > f32(2.4):
        threshold += 3
    threshold = ((threshold+128)&255)-128
    if not f32(evidence-background) > threshold:
        return False, 'contrast'
    if s['area'] < s['minimum_area']:
        return False, 'area'
    return True, 'palm-check'


def forced_type(original_kind, age, current, previous, low_threshold, streak, streak_limit, age_limit):
    low = lambda sample: all(x <= -100. for x in sample[:3]) and sample[3] <= low_threshold
    if streak >= streak_limit and age > age_limit:
        return 1, 'streak'
    if original_kind == 4 and age > 2 and low(current) and low(previous):
        return 1, 'low-history'
    return None, 'keep'
