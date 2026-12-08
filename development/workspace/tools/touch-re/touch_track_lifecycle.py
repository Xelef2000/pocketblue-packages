"""Independent observed track status and missed-contact closure decisions.

Numeric states are retained: these routines do not reconstruct matching,
prediction, initialization, or the full tracker lifecycle.
"""
from touch_geometry import f32


def set_status(s, status, previous_source):
    if status == 2 and s['mode'] == 2:
        return {}
    updates = dict(status=status, streak=(s['streak']+1) & 255 if status == 3 else 0)
    if status == 5 and previous_source == 1 and s['source_flag'] == 0:
        updates['statistics'] = (s['statistics']+1) & 0xffffffff
    return updates


def close_decision(s, cfg, frame, contact_count, previous_source):
    if s['status'] == 1:
        return True, set_status(s, 5, previous_source), 'state-one'
    inside = not (s['x'] <= 0 or cfg['width'] <= s['x'] or s['y'] <= 0) and s['y'] < cfg['height']
    missed = s['missed']
    updates = dict(checked=1)
    high_noise = cfg['high_noise'] == 1
    reason = None
    if s['special'] and inside and missed < 10:
        reason = 'special'
    elif frame['source'] != 0 and missed <= (6 if high_noise else 2):
        reason = 'source-grace'
    elif s['small'] and missed < cfg['small_limit'] and inside and (contact_count > 1 or s['age'] > 5):
        reason = 'small'
    elif high_noise and inside and missed < cfg['noise_limit']:
        reason = 'noise'
    elif (contact_count == 1 and frame['source'] == 0
          and (high_noise or frame['noise'] == 1)
          and not s['velocity'] < cfg['fast_threshold']
          and inside and missed < cfg['fast_limit']):
        reason = 'fast'
    elif missed == 0 and s['match'] != 255:
        reason = 'matched'
    elif s['mode'] == 1 and s['history'] != 0:
        reason = 'history'
    if reason is not None:
        updates.update(status=3, missed=(missed+1) & 255, streak=(s['streak']+1) & 255,
                       elapsed=f32(frame['delta']+s['elapsed']),
                       radius=f32(cfg['radius_step']+s['radius']))
        return False, updates, reason
    updates['missed'] = 0
    updates.update(set_status(s, 4 if s['status'] == 3 else 5, previous_source))
    return True, updates, 'close'


def irregular_history(current, event, flag_a, flag_b, flag_c):
    if event == 1 and (flag_a == 0 or flag_b == 0) and flag_c == 0:
        value = (current+1) & 255
        return value, value
    return 0, current
