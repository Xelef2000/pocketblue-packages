"""Independent bounded jitter state machine after panel/config selection."""
from touch_geometry import f32


def restrict(state, incoming, thresholds, direction_floor, settle_count):
    s = dict(state)
    x, y = incoming
    dx, dy = f32(x-s['x']), f32(y-s['y'])
    ax, ay = abs(dx), abs(dy)
    def directions(a, b):
        tx = max(direction_floor, f32(thresholds[4]*.5))
        ty = max(direction_floor, f32(thresholds[5]*.5))
        s['positive_x'] = int(abs(a) > tx and a > 0.)
        s['negative_x'] = int(abs(a) > tx and a <= 0.)
        s['positive_y'] = int(abs(b) > ty and b > 0.)
        s['negative_y'] = int(abs(b) > ty and b <= 0.)
    if s['status'] == 1:
        if ax <= thresholds[2] and ay <= thresholds[3]:
            s['moving_age'] = 0
            return s
        s['status'] = 2
        directions(dx, dy)
        s['x'], s['y'] = x, y
    elif s['status'] == 0:
        s['initial_age'] = (s['initial_age']+1) & 0xffffffff
        if ax > thresholds[0] or ay > thresholds[1]:
            s['status'] = 2
            directions(dx, dy)
            s['x'], s['y'] = x, y
        if s['initial_age'] > 8:
            s['status'] = 1
            s['moving_age'] = 0
            return s
    else:
        if ax > thresholds[4] or ay > thresholds[5]:
            if s['status'] == 3:
                s['status'] = 2
            directions(dx, dy)
            s['x'], s['y'] = x, y
        else:
            if s['status'] == 2:
                s['anchor_x'], s['anchor_y'] = s['x'], s['y']
                s['status'], s['settling'] = 3, 1
            else:
                adx, ady = f32(x-s['anchor_x']), f32(y-s['anchor_y'])
                if abs(adx) > thresholds[4] or abs(ady) > thresholds[5]:
                    s['settling'], s['status'] = 0, 2
                    directions(adx, ady)
                else:
                    s['settling'] = (s['settling']+1) & 255
                    if s['settling'] == settle_count:
                        s['status'] = 1
            if not s['negative_x' if dx > 0. else 'positive_x']:
                s['x'] = x
            if not s['negative_y' if dy > 0. else 'positive_y']:
                s['y'] = y
    s['moving_age'] = (s['moving_age']+1) & 65535 if s['status'] == 2 else 0
    return s
