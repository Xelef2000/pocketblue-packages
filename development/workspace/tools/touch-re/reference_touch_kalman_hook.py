"""Pinned private layout bridge for Kalman leaves; initializer stays stock."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_kalman import velocity_bucket, select_indexes, update_axis
from reference_touch_velocity_hook import get_float


def calculate_bucket(r, obj):
    # Native local statics cache the config pointer and its initial half period.
    if not r.read(0xd2e440, '<B')[0] & 1:
        r.write(0xd2e438, '<Q', r.read(0xd2e3e0, '<Q')[0])
        r.write(0xd2e440, '<Q', 1)
    cfg = r.read(0xd2e438, '<Q')[0]
    period = r.read(cfg+8, '<H')[0]
    if not r.read(0xd2e450, '<B')[0] & 1:
        r.write(0xd2e448, '<H', period >> 1)
        r.write(0xd2e450, '<Q', 1)
    counter, first, second, selected = velocity_bucket(r.read(obj+0xd9, '<B')[0],
        *r.read(obj+0x74, '<2f'), r.read(obj+0x48, '<f')[0], period, r.read(0xd2e448, '<H')[0])
    r.write(obj+0xd9, '<B', counter)
    r.write(obj+0x70, '<3f', selected, first, second)


def calculate_indexes(r, obj, source):
    cfg = r.read(0xd2e3e0, '<Q')[0]
    return select_indexes(r.read(obj+0x70, '<f')[0], r.read(obj+0x88, '<H')[0], source,
                          r.read(cfg+0x10, '<10H'), r.read(cfg+0x28, '<10H'))


def calculate_axis(r, obj, interval, velocity_index, source, snr_index, axis):
    if axis not in (0, 1) or not 0 <= velocity_index < 10 or not 0 <= snr_index < 10:
        raise ValueError('Unsupported Kalman axis/index')
    cfg, process = (r.read(a, '<Q')[0] for a in (0xd2e3e0, 0xd2e400))
    measurement = r.read(cfg+(0x98 if source == 1 else 0x48+axis*0x28+snr_index*4), '<f')[0]
    reason = 'source-one' if source == 1 else 'table'
    if source != 1 and r.read(obj+0x107, '<B')[0] == 3:
        floor = r.read(cfg+0x9c, '<f')[0]
        if measurement < floor:
            measurement, reason = floor, 'separation-floor'
    predicted, gains, posterior = update_axis(r.read(obj+0xb0+axis*16, '<4f'), interval,
        r.read(process+velocity_index*4, '<I')[0], measurement)
    r.write(obj+0x90+axis*16, '<4f', *predicted)
    r.write(obj+0x60+axis*4, '<f', gains[0])
    r.write(obj+0x68+axis*4, '<f', gains[1])
    r.write(obj+0xb0+axis*16, '<4f', *posterior)
    return reason


def install_reference_touch_kalman(r):
    stats = dict(bucket_calls=0, index_calls=0, axis_calls=0, velocity_indexes={}, snr_indexes={}, axes={}, branches={})
    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address == 0x5c99e4:
            calculate_bucket(r, obj)
            stats['bucket_calls'] += 1
        elif address == 0x5c9bd8:
            velocity, snr = calculate_indexes(r, obj, uc.reg_read(arm.UC_ARM64_REG_W3) & 255)
            r.write(uc.reg_read(arm.UC_ARM64_REG_X1), '<B', velocity)
            r.write(uc.reg_read(arm.UC_ARM64_REG_X2), '<B', snr)
            stats['index_calls'] += 1
            for key, value in (('velocity_indexes', velocity), ('snr_indexes', snr)):
                stats[key][value] = stats[key].get(value, 0)+1
        else:
            axis = uc.reg_read(arm.UC_ARM64_REG_W4)
            reason = calculate_axis(r, obj, get_float(uc, arm.UC_ARM64_REG_S0),
                uc.reg_read(arm.UC_ARM64_REG_W1) & 255, uc.reg_read(arm.UC_ARM64_REG_W2) & 255,
                uc.reg_read(arm.UC_ARM64_REG_W3) & 255, axis)
            stats['axis_calls'] += 1
            stats['axes'][axis] = stats['axes'].get(axis, 0)+1
            stats['branches'][reason] = stats['branches'].get(reason, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5c99e4, 0x5c9bd8, 0x5c9e94):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
