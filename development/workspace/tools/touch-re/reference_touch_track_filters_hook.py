"""Private layout adapter for four track filter/history routines."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_filters import blob_size, coordinate_iir, movement_rectangle, distance_bucket


ADDRESSES = {0x5c8330: 'blob', 0x5c83c0: 'rectangle', 0x5c9070: 'iir', 0x5c84f8: 'bucket'}


def calculate(r, name, obj, report=0, distance=0.):
    if name == 'blob':
        valid = r.read(report+0x30, '<B')[0]
        if valid != 1:
            return False
        cfg = r.read(0xd2e408, '<Q')[0]
        result = blob_size(r.read(obj+0x50, '<2f'), r.read(report+0x18, '<4H'),
                           r.read(cfg, '<f')[0], r.read(cfg+4, '<B')[0], valid)
        r.write(obj+0x50, '<2f', *result)
        return True
    if name == 'rectangle':
        result = movement_rectangle(r.read(obj+0x1d8, '<4f'), r.read(report, '<2f'))
        r.write(obj+0x1d8, '<4f', *result)
        return True
    if name == 'iir':
        enabled = r.read(obj+0x15a, '<B')[0]
        if enabled != 1:
            raw = bytes(r.uc.mem_read(obj+0x18, 8))
            r.uc.mem_write(obj+0x160, raw+raw)
        else:
            result = coordinate_iir(r.read(obj+0x18, '<2f'), r.read(obj+0x168, '<2f'),
                                    r.read(obj+0x15c, '<f')[0], enabled)
            r.write(obj+0x160, '<4f', *(result+result))
        return enabled == 1
    if name != 'bucket':
        raise ValueError('Unknown filter')
    cfg = r.read(0xd2e3e8, '<Q')[0]
    period = r.read(cfg+8, '<H')[0]
    # Single-threaded oracle equivalent of the local-static initializer.
    if not r.read(0xd2e430, '<B')[0] & 1:
        r.write(0xd2e428, '<H', period >> 1)
        r.write(0xd2e430, '<Q', 1)
    half = r.read(0xd2e428, '<H')[0]
    counter, first, second, selected = distance_bucket(
        r.read(obj+0xd0, '<B')[0], *r.read(obj+0x80, '<2f'), distance, period, half)
    r.write(obj+0xd0, '<B', counter)
    r.write(obj+0x7c, '<3f', selected, first, second)
    return True


INLINE = {0x5c74dc: ('blob', 0x5c7564), 0x5c7564: ('rectangle', 0x5c75c0),
          0x5c763c: ('bucket', 0x5c76cc), 0x5c7d1c: ('iir', 0x5c7d64)}


def inline_calculate(r, name, obj, report, distance):
    active = calculate(r, name, obj, report, distance)
    if name == 'rectangle':
        r.uc.reg_write(arm.UC_ARM64_REG_W8, r.read(obj+0xd4, '<I')[0])
        r.uc.reg_write(arm.UC_ARM64_REG_S8, 0)
        r.uc.reg_write(arm.UC_ARM64_REG_S11, 0)
    elif name == 'bucket':
        r.write(obj+0x104, '<B', 0)
        r.write(obj+0x144, '<I', 0)
        r.uc.reg_write(arm.UC_ARM64_REG_X24, 0xd2e3e8)
    elif name == 'iir':
        r.uc.reg_write(arm.UC_ARM64_REG_D0, r.read(obj+0x160, '<Q')[0])
    return active


def install_reference_touch_track_filters(r):
    stats = {name: dict(calls=0, active=0) for name in ADDRESSES.values()}
    stats.update({'inline_'+name: dict(calls=0, active=0) for name in ADDRESSES.values()})
    def replace(uc, address, size, unused):
        name = ADDRESSES.get(address) or INLINE[address][0]
        value = struct.unpack('<f', struct.pack('<I', uc.reg_read(arm.UC_ARM64_REG_S0)))[0]
        if address in INLINE:
            active = inline_calculate(r, name, uc.reg_read(arm.UC_ARM64_REG_X19),
                                      uc.reg_read(arm.UC_ARM64_REG_X20), value)
            name = 'inline_'+name
            resume = INLINE[address][1]
        else:
            active = calculate(r, name, uc.reg_read(arm.UC_ARM64_REG_X0),
                               uc.reg_read(arm.UC_ARM64_REG_X1), value)
            resume = uc.reg_read(arm.UC_ARM64_REG_LR)
        stats[name]['calls'] += 1
        stats[name]['active'] += int(active)
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (*ADDRESSES, *INLINE):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
