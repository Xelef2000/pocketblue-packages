"""Independent binary32 motion/error and reported-position updates.

Finite sensor coordinates and positive frame intervals are the supported domain.
Prediction gains are supplied by the caller; this does not compute Kalman gains.
"""
import struct
from touch_geometry import f32


def approximate_root(value):
    """One inverse-root refinement followed by multiplication, rounded per step."""
    bits = struct.unpack('<i', struct.pack('<f', value))[0]
    estimate = struct.unpack('<f', struct.pack('<I', (0x5f3759df-(bits >> 1)) & 0xffffffff))[0]
    correction = f32(f32(f32(value*-.5)*estimate)*estimate)
    return f32(f32(estimate*value)*f32(correction+1.5))


def distance(first, second):
    dx, dy = (f32(a-b) for a, b in zip(first, second))
    return approximate_root(f32(f32(dx*dx)+f32(dy*dy)))


def prediction_error(current, predicted, status, previous, incoming):
    error = incoming if status == 1 else distance(current, predicted)
    return f32(error-previous), error


def speed(current, previous, status, elapsed, interval):
    denominator = f32(interval+(elapsed if status == 3 else 0.))
    if denominator <= 0:
        raise ValueError('Motion requires a positive elapsed interval')
    length = distance(current, previous)
    dy = f32(current[1]-previous[1])
    vertical = -dy if dy < 0 else dy
    return length, f32(length/denominator), f32(vertical/denominator)


def reported_update(state, config, interval):
    s, c = state, config
    current, predicted = s['current'], s['predicted']
    branches = []
    if s['status'] == 1:
        threshold = c['initial_threshold']
        if c['previous_source'] == 1 or any(v == 0. or v == limit for v, limit in zip(current, c['bounds'])):
            threshold = f32(threshold*c['edge_scale'])
            branches.append('edge-source')
        if c['noise'] != 0:
            threshold = c['noise_threshold']
            branches.append('noise')
        if distance(current, s['reported']) >= threshold:
            if interval <= 0:
                raise ValueError('Initial velocity requires a positive frame interval')
            inverse = f32(1./interval)
            velocity = tuple(f32(f32(a-b)*inverse) for a, b in zip(current, s['reported']))
            branches.append('initial-moving')
        else:
            velocity = (0., 0.)
            branches.append('initial-stationary')
        return dict(reported=current, predicted=current, velocity=velocity,
                    age=(s['age']+1) & 255, initial=1), branches
    differences = tuple(f32(a-b) for a, b in zip(current, predicted))
    if s['status'] == 3 and all(abs(v) >= c['direct_threshold'] for v in s['velocity']):
        reported = current
        branches.append('direct')
    else:
        reported = tuple(f32(p+f32(g*d)) for p, g, d in zip(predicted, s['position_gain'], differences))
        branches.append('filtered')
    velocity = tuple(f32(v+f32(g*d)) for v, g, d in zip(s['velocity'], s['velocity_gain'], differences))
    clipped = []
    for value, limit in zip(reported, c['bounds']):
        if value < 0.:
            value = 0.
            branches.append('lower-clip')
        if value > limit:
            value = limit
            branches.append('upper-clip')
        clipped.append(value)
    return dict(reported=tuple(clipped), velocity=velocity,
                age=s['age']+1 if s['age'] < 254 else s['age'], initial=0), branches
