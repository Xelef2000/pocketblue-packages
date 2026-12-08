"""Owned pen telemetry counter transitions; no telemetry output or file I/O."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
import math


def counter(r, obj, index, value, flag=1, assign=False):
    index &= 0xFFFFFFFF; value &= 0xFFFFFFFF
    if index >= r.read(obj + 0x50, '<I')[0] or (not assign and not value): return
    pointer = r.read(r.read(obj + 0x10, '<Q')[0], '<Q')[0] + index * 8
    if assign:
        if r.read(pointer, '<I')[0] != value:
            r.write(pointer, '<I', value)
            if flag & 1: r.write(obj + 8, '<B', 1)
        r.write(pointer + 4, '<I', 0)
    else:
        r.write(pointer + 4, '<I', (r.read(pointer + 4, '<I')[0] + value) & 0xFFFFFFFF)
        if flag & 1: r.write(obj + 8, '<B', 1)


def run_stats(r, address, args, floats=(0., 0.)):
    obj = args[0]; a, b, c, d = (list(args[1:]) + [0] * 4)[:4]
    signed = lambda v: (v & 0xFFFFFFFF) - (0x100000000 if v & 0x80000000 else 0)
    add = lambda index, value=1: counter(r, obj, index, value)
    bucket = lambda v, edges: sum(not v < edge for edge in edges)
    if address == 0x3A2E28: counter(r, obj, a, b, c)
    elif address == 0x3A28A4: counter(r, obj, a, b, c, True)
    elif address == 0x3A3C9C: r.write(obj + 8, '<B', 1)
    elif address in (0x3A9F44, 0x3AA0A0):
        a &= 65535
        if a: add((0x2D if address == 0x3A9F44 else 0x37) + bucket(a, (250,500,750,1000,1500,2000,2500,3000,3500)))
    elif address == 0x3ADEE4:
        if a & 1: add(3 + (b & 1))
    elif address == 0x3ADF04:
        if a & 1: add((((b & 65535) * 0x1D215E798) >> 43) + 5)
    elif address == 0x3ADF34:
        if a & 1: add(14)
    elif address == 0x3ADF4C:
        if a & 1: add((23 if c & 1 else 16) + bucket(signed(b), (-800,-300,-50,50,300,800)))
    elif address == 0x3ADFCC:
        if a & 0xFFFFFFFF: add(32 + bucket(signed(a), (350,700,1400,2800,5600)))
    elif address == 0x3AE038:
        a &= 0xFFFFFFFF; b &= 0xFFFFFFFF; total = (a + b) & 0xFFFFFFFF
        if total:
            add(38 + bucket(a * 100. / total, (1.,2.,4.,20.,80.)))
            if not b: add(44 + bucket(a, (10,100,200,400,800)))
    elif address == 0x3AE174:
        if a & 1:
            add(50 + bucket(floats[0], (-50.,-20.,0.,20.,50.,100.)))
            add(57 + bucket(floats[1], (20.,40.,70.,100.,150.)))
    elif address == 0x3AE2C4:
        if (a ^ b) & 1: add(63 if a & 1 else 64)
        if (c ^ d) & 1: add(65 if c & 1 else 66)
    elif address == 0x3A9E50:
        count = r.read(a + 6, '<B')[0]
        for i in range(8):
            if i < count:
                entry = a + 9 + i * 29
                age = (r.read(entry + 18, '<B')[0] - 1) & 255
                counter(r, obj, age + 33, r.read(entry, '<I')[0], 1, True)
                counter(r, obj, age + 38, r.read(entry + 4, '<H')[0], 1, True)
                valid = r.read(entry + 8, '<B')[0] != 0
                raw_voltage = r.read(entry + 9, '<f')[0] * 100. if valid else 0.
                try: voltage = f32(raw_voltage)
                except OverflowError: voltage = math.copysign(math.inf, raw_voltage)
                value = 0 if math.isnan(voltage) or voltage <= 0 else 0xFFFFFFFF if voltage >= 0xFFFFFFFF else int(voltage)
                counter(r, obj, age + 65, value, int(valid), True)
            else:
                for base in (33,38,65): counter(r, obj, base + i, 0, 0, True)
    else: raise ValueError('unsupported pen telemetry counter entry')


ADDRESSES = (0x3A2E28,0x3A28A4,0x3A3C9C,0x3A9F44,0x3AA0A0,0x3ADEE4,0x3ADF04,0x3ADF34,0x3ADF4C,0x3ADFCC,0x3AE038,0x3AE174,0x3AE2C4,0x3A9E50)

def install_reference_pen_stats_counters(r):
    import struct
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, 'UC_ARM64_REG_X' + str(i))) for i in range(5)]
        floats = [struct.unpack('<f', struct.pack('<I', uc.reg_read(reg)))[0] for reg in (arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1)]
        run_stats(r, address, args, floats)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in ADDRESSES: r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
