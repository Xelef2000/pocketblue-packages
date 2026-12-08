"""Pinned private ABI bridge for motion helpers and their active inline block."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_velocity import prediction_error, speed, reported_update
from reference_touch_track_lifecycle_hook import previous_source

FIELDS = dict(current=(0x38, '2f'), predicted=(0x20, '2f'), reported=(0x18, '2f'),
              velocity=(0x58, '2f'), position_gain=(0x60, '2f'), velocity_gain=(0x68, '2f'),
              status=(0xd4, 'I'), age=(0x10c, 'B'), initial=(0xd8, 'B'))


def get_float(uc, reg):
    return struct.unpack('<f', struct.pack('<I', uc.reg_read(reg)))[0]


def put_float(uc, reg, value):
    uc.reg_write(reg, struct.unpack('<I', struct.pack('<f', value))[0])


def calculate_error(r, obj, incoming):
    delta, error = prediction_error(r.read(obj+0x38, '<2f'), r.read(obj+0x20, '<2f'),
        r.read(obj+0xd4, '<I')[0], r.read(obj+0xf4, '<f')[0], incoming)
    r.write(obj+0xf4, '<f', error)
    return delta, error


def calculate_speed(r, obj, interval):
    result = speed(r.read(obj+0x38, '<2f'), r.read(obj+0x28, '<2f'),
        r.read(obj+0xd4, '<I')[0], r.read(obj+0x144, '<f')[0], interval)
    r.write(obj+0x48, '<2f', *result[1:])
    return result[0]


def calculate_reported(r, obj, interval):
    state = {k: r.read(obj+offset, '<'+fmt) for k, (offset, fmt) in FIELDS.items()}
    state = {k: v[0] if len(v) == 1 else v for k, v in state.items()}
    bounds = r.read(obj+0x1a0, '<Q')[0]
    matching, prediction = (r.read(a, '<Q')[0] for a in (0xd2e3d0, 0xd2e3f8))
    config = dict(bounds=r.read(bounds+0x18, '<2f'),
        initial_threshold=r.read(matching+0x28, '<f')[0], edge_scale=r.read(matching+0x34, '<f')[0],
        noise_threshold=r.read(matching+0x2c, '<f')[0], noise=r.read(0xd2e3c0, '<B')[0],
        previous_source=previous_source(r) if state['status'] == 1 else 0,
        direct_threshold=r.read(prediction+8, '<f')[0])
    updates, branches = reported_update(state, config, interval)
    for key, value in updates.items():
        offset, fmt = FIELDS[key]
        r.write(obj+offset, '<'+fmt, *(value if isinstance(value, tuple) else (value,)))
    return branches


def inline_calculate(r, obj, frame):
    # Start after report intensity storage; end before the distance bucket update.
    old_error = r.read(obj+0xf4, '<f')[0]
    _, error = calculate_error(r, obj, get_float(r.uc, arm.UC_ARM64_REG_S8))
    interval = r.read(frame+0x24, '<f')[0]
    length = calculate_speed(r, obj, interval)
    put_float(r.uc, arm.UC_ARM64_REG_S8, error)
    put_float(r.uc, arm.UC_ARM64_REG_S9, old_error)
    put_float(r.uc, arm.UC_ARM64_REG_S0, length)
    r.uc.reg_write(arm.UC_ARM64_REG_X8, 0xd2e000)


def install_reference_touch_velocity(r):
    stats = dict(error_calls=0, speed_calls=0, inline_calls=0, reported_calls=0, statuses={}, branches={})
    def replace(uc, address, size, unused):
        if address == 0x5c75cc:
            obj = uc.reg_read(arm.UC_ARM64_REG_X19)
            inline_calculate(r, obj, uc.reg_read(arm.UC_ARM64_REG_X21))
            stats['inline_calls'] += 1
            resume = 0x5c763c
        else:
            obj = uc.reg_read(arm.UC_ARM64_REG_X0)
            arg = uc.reg_read(arm.UC_ARM64_REG_X1)
            if address == 0x5c8414:
                error_ptr = uc.reg_read(arm.UC_ARM64_REG_X2)
                delta, error = calculate_error(r, obj, r.read(error_ptr, '<f')[0])
                r.write(arg, '<f', delta)
                r.write(error_ptr, '<f', error)
                stats['error_calls'] += 1
            elif address == 0x5c847c:
                r.write(arg, '<f', calculate_speed(r, obj, get_float(uc, arm.UC_ARM64_REG_S0)))
                stats['speed_calls'] += 1
            else:
                branches = calculate_reported(r, obj, get_float(uc, arm.UC_ARM64_REG_S0))
                stats['reported_calls'] += 1
                status = r.read(obj+0xd4, '<I')[0]
                stats['statuses'][status] = stats['statuses'].get(status, 0)+1
                for branch in branches:
                    stats['branches'][branch] = stats['branches'].get(branch, 0)+1
            resume = uc.reg_read(arm.UC_ARM64_REG_LR)
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (0x5c8414, 0x5c847c, 0x5c8748, 0x5c75cc):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
