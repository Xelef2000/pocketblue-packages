"""Private ABI adapter for independent geometry; replaced stock body is skipped."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_geometry import antenna_to_mm


def install_reference_touch_geometry(runtime):
    stats = {'calls': 0, 'stitched_calls': 0, 'edge_pitch_calls': 0}

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        axis = uc.reg_read(arm.UC_ARM64_REG_W1)
        position = struct.unpack('<f', struct.pack('<I', uc.reg_read(arm.UC_ARM64_REG_S0)))[0]
        cfg = runtime.read(obj+0x40, '<Q')[0]
        edges = runtime.read(cfg+0x70, '<2H')
        topology = runtime.read(obj+0x48, '<I')[0]
        result = antenna_to_mm(position, axis,
            pitches=runtime.read(cfg+0x40, '<2f'), lengths=runtime.read(cfg+0x28, '<2f'),
            counts=runtime.read(cfg+0x54, '<2H'), edge_counts=edges,
            edge_pitches=runtime.read(cfg+0x60, '<2d'), flips=runtime.read(cfg+0x48, '<2B'),
            topology=topology, seam_axis=runtime.read(obj+0x58, '<I')[0],
            seam_threshold=runtime.read(obj+0x64, '<f')[0],
            seam_index=runtime.read(obj+0x68, '<H')[0], seam_origin=runtime.read(obj+0x6c, '<f')[0])
        uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', result))[0])
        stats['calls'] += 1
        stats['stitched_calls'] += int(topology == 2)
        stats['edge_pitch_calls'] += int(any(edges))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ba000, end=0x5ba000)
    return stats
