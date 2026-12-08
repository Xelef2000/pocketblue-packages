"""Private layout/ABI adapter for TrackedFinger::UpdateMatchLimit."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_match_limit import match_limit


def calculate(r, obj, delta, error, source):
    matching, pixel = (r.read(a, '<Q')[0] for a in (0xd2e3d0, 0xd2e3f0))
    bounds = r.read(obj+0x1a0, '<Q')[0]
    s = {name: r.read(obj+offset, '<'+fmt)[0] for name, offset, fmt in (
        ('distance', 0x7c, 'f'), ('separation', 0x107, 'B'), ('status', 0xd4, 'I'),
        ('vx', 0x58, 'f'), ('vy', 0x5c, 'f'), ('vertical_speed', 0x4c, 'f'),
        ('mode', 0x10d, 'B'), ('edge_counter', 0x140, 'B'), ('x', 0x28, 'f'),
        ('y', 0x2c, 'f'), ('area', 0x100, 'f'), ('age', 0x150, 'I'))}
    c = {name: r.read(matching+offset, '<f')[0] for name, offset in (
        ('fallback', 0x40), ('separation_extra', 0x50), ('new_extra', 0x44),
        ('stationary_noise', 0x2c), ('stationary', 0x28), ('error_threshold', 0x24),
        ('speed_threshold', 0x1c), ('speed_extra', 0x20), ('noise_extra', 0x30))}
    c.update(table=[r.read(matching+8+2*i, '<2B') for i in range(4)],
             noise=r.read(0xd2e3c0, '<B')[0], width=r.read(bounds+0x18, '<f')[0],
             height=r.read(bounds+0x1c, '<f')[0], edge_duration=r.read(pixel+0x2c, '<B')[0],
             edge_extra=r.read(pixel+0x1c, '<f')[0], maximum=r.read(matching+0x54, '<H')[0],
             minimum=r.read(matching+0x56, '<B')[0], minimum_duration=r.read(matching+0x5b, '<B')[0])
    radius, counter, branches = match_limit(s, c, delta, error, source)
    r.write(obj+0xf8, '<f', radius)
    r.write(obj+0x140, '<B', counter)
    return branches


def install_reference_touch_match_limit(r):
    stats = dict(calls=0, branches={})
    def replace(uc, address, size, unused):
        args = [struct.unpack('<f', struct.pack('<I', uc.reg_read(reg)))[0]
                for reg in (arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1)]
        branches = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0), *args,
                             uc.reg_read(arm.UC_ARM64_REG_W1) & 255)
        stats['calls'] += 1
        for branch in branches:
            stats['branches'][branch] = stats['branches'].get(branch, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5c8dec, end=0x5c8dec)
    return stats
