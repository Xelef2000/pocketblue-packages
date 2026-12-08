"""Pinned sample-selection bridge; physical window construction remains stock."""
import struct

from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_edge_samples import select_samples


def install_reference_edge_samples(runtime):
    stats = {'calls': 0, 'axes': [0, 0], 'low': 0, 'high': 0}

    def replace(uc, address, size, unused):
        axis = uc.reg_read(arm.UC_ARM64_REG_X27)
        if axis not in (0, 1) or uc.reg_read(arm.UC_ARM64_REG_W23) != axis:
            raise ValueError('Unverified axis relationship')
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        antenna = uc.reg_read(arm.UC_ARM64_REG_W22)
        lower = uc.reg_read(arm.UC_ARM64_REG_W11)
        upper = uc.reg_read(arm.UC_ARM64_REG_W12)
        selected = select_samples(antenna, lower, upper,
                                  runtime.read(sp+0x20+axis, '<B')[0],
                                  runtime.read(sp+0x18+axis, '<B')[0])
        tip = uc.reg_read(arm.UC_ARM64_REG_X26)
        ring = sp+0xd0+axis*72
        for registers, indices, base in (
                ((2, 3), selected.tip, tip+axis*72),
                ((0, 4, 5), selected.cross_tip, tip+(axis ^ 1)*72),
                ((7, 16, 17), selected.ring, ring)):
            for register, index in zip(registers, indices):
                uc.reg_write(getattr(arm, 'UC_ARM64_REG_D'+str(register)),
                             runtime.read(base+index*8, '<Q')[0])
        identity = uc.reg_read(arm.UC_ARM64_REG_X20)
        vendor = runtime.read(identity+0x2b7, '<B')[0]
        if vendor <= 2:
            history = runtime.read(0xc2e238, '<Q')[0]
            gain = runtime.read(history+0x148+vendor*8, '<f')[0]
        else:
            gain = struct.unpack('<f', struct.pack('<I', uc.reg_read(arm.UC_ARM64_REG_S8)))[0]
        uc.reg_write(arm.UC_ARM64_REG_D1, struct.unpack('<Q', struct.pack('<d', gain))[0])
        runtime.write(uc.reg_read(arm.UC_ARM64_REG_X24)+axis, '<B', selected.offset)
        # Live-outs of this block: X1/X2 edge flags; W8 untruncated offset
        # (later added to the antenna); feature index; far-ring pointer/index;
        # loaded doubles. Other scratch registers/NZCV are overwritten before
        # use by the ratio block. FPSR side effects are outside this bridge.
        signed_distance = ((antenna-lower+128) & 255)-128
        offset = -signed_distance if selected.low else upper-antenna
        for register, value in ((1, int(selected.low)), (2, int(selected.high)),
                                (8, offset & 0xffffffff),
                                (9, runtime.read(0x2a399a+axis, '<B')[0]),
                                (12, selected.far_ring), (15, ring)):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(register)), value)
        stats['calls'] += 1
        stats['axes'][axis] += 1
        stats['low'] += selected.low
        stats['high'] += selected.high
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x673028)

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672f28, end=0x672f28)
    return stats
