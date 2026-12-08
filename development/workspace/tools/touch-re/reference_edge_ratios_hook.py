"""Private pinned arithmetic-block bridge, not an entire edge estimator."""
import math
import struct

from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_edge_ratios import edge_ratios


def install_reference_edge_ratios(runtime):
    stats = {'calls': 0, 'nonfinite_outputs': 0}

    def replace(uc, address, size, unused):
        def double(number):
            return struct.unpack('<d', struct.pack('<Q', uc.reg_read(
                getattr(arm, 'UC_ARM64_REG_D'+str(number)))))[0]
        aux = uc.reg_read(arm.UC_ARM64_REG_X19)
        index = uc.reg_read(arm.UC_ARM64_REG_X9)
        if index not in (96, 113):
            raise ValueError('Unverified edge feature output index')
        far = uc.reg_read(arm.UC_ARM64_REG_X15) + 8*uc.reg_read(arm.UC_ARM64_REG_X12)
        result = edge_ratios([double(2), double(3)],
                             [double(0), double(4), double(5)],
                             [double(7), double(16), double(17)],
                             runtime.read(far, '<d')[0], double(1))
        runtime.write(aux + 0x9a0 + index*8, '<17d', *result)
        # Live-outs used by the following branch/call: ratio in D0 and the
        # result of TST W8,#0xff. Other clobbered scratch registers are dead.
        # FPSR exception flags are not modeled by this bounded research bridge.
        uc.reg_write(arm.UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', result[0]))[0])
        uc.reg_write(arm.UC_ARM64_REG_NZCV,
                     0 if uc.reg_read(arm.UC_ARM64_REG_W8) & 255 else 1 << 30)
        stats['calls'] += 1
        stats['nonfinite_outputs'] += sum(not math.isfinite(x) for x in result)
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x673148)

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x673028, end=0x673028)
    return stats
