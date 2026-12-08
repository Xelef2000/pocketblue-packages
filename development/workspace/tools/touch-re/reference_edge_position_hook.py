"""Private ABI adapter for edge mapping and affine position conversion."""
import struct

from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_edge_position import edge_position, select_edge_mapping


def install_reference_edge_position(runtime):
    stats = {'calls': 0, 'no_edge': 0, 'generic_coefficients': 0}

    def replace(uc, address, size, unused):
        obj, low, high, antenna, subtype, vendor, axis = (
            uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(7))
        axis &= 0xffffffff
        vendor &= 0xffffffff
        if axis not in (0, 1) or vendor not in range(4):
            raise ValueError('Unverified edge axis/vendor')
        antenna &= 255
        bounds = runtime.read(runtime.read(obj+0x248, '<Q')[0]+4+axis*2, '<2B')
        selected = select_edge_mapping(bool(low & 1), bool(high & 1), antenna, bounds)
        if selected is None:
            result = 0.
            stats['no_edge'] += 1
        else:
            slot, direction = selected
            table = runtime.read(obj+0x838+axis*8, '<Q')[0]
            index = runtime.read(table+slot, '<B')[0]
            if index >= 6:
                raise ValueError('Unverified edge coefficient index')
            generic = bool(subtype & 255)
            table_offset = 0x908 if generic else 0x848 + vendor*48
            coefficients = runtime.read(runtime.read(obj+table_offset+index*8, '<Q')[0], '<2f')
            ratio = struct.unpack('<d', struct.pack('<Q', uc.reg_read(arm.UC_ARM64_REG_D0)))[0]
            result = edge_position(antenna, direction, ratio, coefficients)
            stats['generic_coefficients'] += generic
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', result))[0])
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x67e934, end=0x67e934)
    return stats
