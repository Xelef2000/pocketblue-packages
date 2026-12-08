"""Independent matching-radius update; not contact assignment or prediction."""
from touch_geometry import f32


def match_limit(state, config, error_delta, error, source):
    s, c = state, config
    bucket = next((i for i, (threshold, _) in enumerate(c['table'])
                   if s['distance'] <= threshold), 4)
    radius = float(c['table'][bucket][1]) if bucket < 4 else c['fallback']
    radius = f32(radius+error)
    branches = [f'bucket-{bucket}']
    def add(value, name):
        nonlocal radius
        radius = f32(radius+value)
        branches.append(name)
    if s['separation'] == 3:
        add(c['separation_extra'], 'separation')
    if s['status'] == 1:
        add(c['new_extra'], 'new')
        if s['vx'] == 0. and s['vy'] == 0.:
            add(c['stationary_noise'] if c['noise'] == 1 else c['stationary'], 'stationary')
    if abs(error_delta) >= c['error_threshold']:
        add(f32(abs(error_delta)*3.), 'error')
    if source == 0:
        if s['vertical_speed'] > c['speed_threshold']:
            add(c['speed_extra'], 'speed')
        if c['noise'] == 1:
            add(c['noise_extra'], 'noise')
    edge = s['x'] == 0. or s['y'] == 0. or s['x'] == c['width'] or s['y'] == c['height']
    counter = s['edge_counter']
    if s['mode'] != 3 or (s['status'] == 1 and edge):
        counter = c['edge_duration']
    if counter:
        add(c['edge_extra'], 'edge')
        if s['status'] == 1 or not edge:
            counter = (counter-1) & 255
    if radius > c['maximum']:
        radius = float(c['maximum'])
        branches.append('maximum')
    duration = (c['minimum_duration']+(15 if s['area'] > 9. else 0)) & 255
    if radius < c['minimum'] and s['age'] < duration:
        radius = float(c['minimum'])
        branches.append('minimum')
    return radius, counter, branches
