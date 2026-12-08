"""Explicit offline substitution of ONE stock stage with the independent reference.

Never used by the stock baseline unless requested. Not a deployed driver patch.
"""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_position_alpha import AlphaConfig, PositionAlpha


def install_reference_alpha(runtime):
    state = {'calls': 0}

    def substitute(uc, address, size, unused):
        smoother = uc.reg_read(arm.UC_ARM64_REG_X0)
        report = uc.reg_read(arm.UC_ARM64_REG_X1)
        bias_pointer = uc.reg_read(arm.UC_ARM64_REG_X2)
        config = runtime.read(smoother, '<Q')[0]
        stage = PositionAlpha(AlphaConfig(
            bool(runtime.read(config + 0x130, '<B')[0]),
            runtime.read(config + 0x170, '<f')[0],
            runtime.read(config + 0x128, '<f')[0]))
        counter, active = runtime.read(smoother + 0xa0, '<BB')
        if counter > 20 or active > 1:
            raise RuntimeError('Reference alpha received unmodeled guard state')
        stage.counter, stage.guard_active = counter, bool(active)
        denominator = struct.unpack('<f', struct.pack('<I', uc.reg_read(arm.UC_ARM64_REG_S0)))[0]
        b4, b5 = runtime.read(report + 0xb4, '<BB')
        weight, bias = stage.update(
            runtime.read(smoother + 0x18, '<ii'), runtime.read(report, '<ii'),
            runtime.read(smoother + 0xa4, '<I')[0], denominator,
            runtime.read(bias_pointer, '<f')[0], flag_b4=bool(b4), flag_b5=bool(b5))
        runtime.write(smoother + 0xa0, '<BB', stage.counter, stage.guard_active)
        runtime.write(smoother + 0x98, '<ff', *stage.delta)
        runtime.write(bias_pointer, '<f', bias)
        uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', weight))[0])
        state['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, substitute, begin=0x64b02c, end=0x64b02c)
    return state
