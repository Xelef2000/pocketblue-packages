"""Private interior bridge; stock GetRegionIdx routing remains in use."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_jitter import restrict

FIELDS = dict(x=(0, 'f'), y=(4, 'f'), anchor_x=(0xdc, 'f'), anchor_y=(0xe0, 'f'),
              status=(0xe4, 'I'), initial_age=(0xe8, 'I'), settling=(0xec, 'B'),
              positive_x=(0xed, 'B'), positive_y=(0xee, 'B'), negative_x=(0xef, 'B'),
              negative_y=(0xf0, 'B'), moving_age=(0xf2, 'H'))


def calculate(r, obj, region, source):
    if region not in (0, 1):
        raise ValueError('Unsupported jitter region')
    cfg = r.read(0xd2e3d8, '<Q')[0]
    flags = r.read(obj+0x1b0, '<Q')[0]
    alternate = r.read(flags+region, '<B')[0] != 0
    table = cfg+(0x58 if alternate else 0xc)+(0x20 if source != 0 else 0)
    state = {key: r.read(obj+offset, '<'+fmt)[0] for key, (offset, fmt) in FIELDS.items()}
    result = restrict(state, r.read(obj+0x160, '<2f'), r.read(table, '<6f'),
                      r.read(cfg+0x98, '<f')[0], r.read(cfg+0x9c, '<B')[0])
    for key, (offset, fmt) in FIELDS.items():
        r.write(obj+offset, '<'+fmt, result[key])
    return state['status'], result['status'], (state['x'], state['y']) != (result['x'], result['y']), alternate


def install_reference_touch_jitter(r):
    stats = dict(calls=0, transitions=0, moved=0, states={}, alternate=0)
    def replace(uc, address, size, unused):
        old, new, moved, alternate = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X19),
            uc.reg_read(arm.UC_ARM64_REG_W0), uc.reg_read(arm.UC_ARM64_REG_W20) & 255)
        stats['calls'] += 1
        stats['transitions'] += int(old != new)
        stats['moved'] += int(moved)
        stats['alternate'] += int(alternate)
        stats['states'][new] = stats['states'].get(new, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x5c93fc)
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5c90f4, end=0x5c90f4)
    return stats
