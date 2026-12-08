"""Private replay bridge for the independent five-sample tail centroid."""
import math
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_centroid import tail_centroid


def install_reference_centroid(runtime):
    stats = {'calls': 0, 'null_inputs': 0, 'nan_outputs': 0}

    def replace(uc, address, size, unused):
        data = uc.reg_read(arm.UC_ARM64_REG_X1)
        centre = uc.reg_read(arm.UC_ARM64_REG_X2) & 255
        if centre >= 128:
            centre -= 256
        value = tail_centroid(runtime.read(data + 8, '<5I') if data else None, centre)
        # Stock returns a scalar double in D0, zeroing the upper vector lane.
        bits = struct.unpack('<Q', struct.pack('<d', value))[0]
        uc.reg_write(arm.UC_ARM64_REG_Q0, bits)
        stats['calls'] += 1
        stats['null_inputs'] += int(not data)
        stats['nan_outputs'] += int(math.isnan(value))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x674c88, end=0x674c88)
    return stats
