"""Private memory adapter; requires already initialized shared tracker data."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_lifecycle import close_decision, set_status, irregular_history


FIELDS = dict(x=(0x20, 'f'), y=(0x24, 'f'), velocity=(0x70, 'f'),
              status=(0xd4, 'I'), streak=(0xdb, 'B'), age=(0xf2, 'H'),
              radius=(0xf8, 'f'), missed=(0x104, 'B'), match=(0x106, 'B'),
              checked=(0x108, 'B'), small=(0x109, 'B'), mode=(0x10d, 'B'),
              history=(0x138, 'Q'), elapsed=(0x144, 'f'), source_flag=(0x14c, 'I'),
              special=(0x188, 'B'), statistics=(0x1cc, 'I'))


def read_state(r, obj):
    return {k: r.read(obj+offset, '<'+fmt)[0] for k, (offset, fmt) in FIELDS.items()}


def write_state(r, obj, updates):
    for key, value in updates.items():
        offset, fmt = FIELDS[key]
        r.write(obj+offset, '<'+fmt, value)


def previous_source(r):
    if not r.read(0xd2a110, '<B')[0] & 1:
        raise ValueError('Shared touch data must be initialized before lifecycle replacement')
    return r.read(0xd2a0e0+32, '<I')[0]


def calculate(r, obj, frame, count):
    source = r.read(frame, '<B')[0]
    small, matching, prediction, fast = (r.read(a, '<Q')[0] for a in
                                       (0xd2e3c8, 0xd2e3d0, 0xd2e3f8, 0xd2e418))
    bounds = r.read(obj+0x1a0, '<Q')[0]
    cfg = dict(width=r.read(bounds+0x18, '<f')[0], height=r.read(bounds+0x1c, '<f')[0],
               high_noise=r.read(0xd2e3c0, '<B')[0],
               small_limit=r.read(small+(5 if source == 0 else 8), '<B')[0],
               noise_limit=r.read(prediction+12, '<B')[0],
               fast_threshold=r.read(fast+4, '<f')[0], fast_limit=r.read(fast+8, '<B')[0],
               radius_step=r.read(matching+0x48, '<f')[0])
    info = dict(source=source, noise=r.read(frame+0x28, '<B')[0], delta=r.read(frame+0x24, '<f')[0])
    closed, updates, reason = close_decision(read_state(r, obj), cfg, info, count, previous_source(r))
    write_state(r, obj, updates)
    return closed, reason


def install_reference_touch_track_lifecycle(r):
    stats = dict(close_calls=0, closed=0, reasons={}, status_calls=0, history_calls=0)
    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        arg = uc.reg_read(arm.UC_ARM64_REG_X1)
        if address == 0x5ca864:
            closed, reason = calculate(r, obj, arg, uc.reg_read(arm.UC_ARM64_REG_W2) & 255)
            stats['close_calls'] += 1
            stats['closed'] += int(closed)
            stats['reasons'][reason] = stats['reasons'].get(reason, 0)+1
            uc.reg_write(arm.UC_ARM64_REG_X0, int(closed))
        elif address == 0x5c96f4:
            write_state(r, obj, set_status(read_state(r, obj), arg & 0xffffffff, previous_source(r)))
            stats['status_calls'] += 1
        else:
            current = r.read(obj+0x2eae, '<B')[0]
            flags = [r.read(arg+offset, '<B')[0] for offset in (0xb75d, 0xaf80, 0xaf84)]
            values = irregular_history(current, uc.reg_read(arm.UC_ARM64_REG_W2) & 255, *flags)
            r.write(obj+0x2eae, '<2B', *values)
            stats['history_calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5ca864, 0x5c96f4, 0x5c1984):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
