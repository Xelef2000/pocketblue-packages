"""Report eligibility and trailing track state updates."""
from touch_geometry import f32


def average_area(age, previous, incoming):
    count = f32(float(age))
    return f32(f32(f32(previous*f32(count+1.))+incoming)/f32(count+2.))


def report_eligibility(s):
    reason = 'accepted'
    if s['noise'] == 1 and s['age'] < s['noise_delay']:
        reason = 'noise-delay'
    elif s['frame_gate'] == 1 and s['age'] < s['source_delay']:
        reason = 'source-delay'
    elif not s['valid'] and not s['source_flag']:
        reason = 'invalid'
    enabled = int(reason == 'accepted')
    pending = s['pending']
    if pending and enabled and not (s['status'] == 1 and s['mode'] == 2):
        if s['kind'] == 8 and s['age'] < 2:
            reason = 'kind-delay'
        elif s['inside'] and (s['source'] == 1 or s['frame_special'] == 1) and s['age'] < 3:
            reason = 'virtual-delay'
        else:
            pending = 0
    return enabled, pending, reason
