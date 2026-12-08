"""Single-finger matching gates and action selection for finite binary32 inputs."""
import math
from touch_geometry import f32
from touch_velocity import distance


def match_threshold(s):
    source = s['source']
    if source == 1:
        limit = s['base_limit']
        if s['status'] == 3:
            limit = f32(limit+s['status_allowance'])
    else:
        limit = s['radius']
        if s['frame_mode'] == 0:
            age = f32((s['report_age']-s['track_age'])*f32(.01))
            if age > 0:
                extension = f32(age*f32(s['speed']*s['interval']))
                limit = f32(limit+(-extension if extension < 0 else extension))
    if source == 1 or s['frame_mode'] == 0:
        if s['full_allowance'] == 1:
            limit = f32(limit+s['extra_limit'])
        elif s['half_allowance'] == 1:
            limit = f32(limit+f32(s['extra_limit']*.5))
    return limit


def match_policy(s):
    source = s['source']
    limit = match_threshold(s)
    gate = 'accepted'
    if f32(math.sqrt(s['squared_distance'])) > limit:
        gate = 'primary-rejected'
    elif s['status'] == 3:
        secondary = f32(s['secondary_limit']*max(s['streak'], 1))
        if distance(s['report_position'], s['reported_position']) > secondary:
            gate = 'secondary-rejected'
    if gate != 'accepted':
        action = ('close-open' if source in (2, 3, 4) else
                  'close' if source == 1 else 'open' if source == 0 else 'none')
    elif source == 1:
        action = 'account'
    elif source in (0, 2, 3, 4):
        action = 'add' if s['track_enabled'] or s['report_enabled'] else 'close-open'
    else:
        action = 'none'
    return action, gate
