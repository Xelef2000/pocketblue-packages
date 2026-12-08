"""Independent detector palm-map lookup."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_palm_map import map_cell


def install_reference_touch_detection_palm_map(r):
    stats = dict(calls=0, disabled=0, gated=0, outside=0, tested=0, palm=0)
    def bridge(uc, address, size, unused):
        obj, track = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        stats['calls'] += 1
        result = 0
        if not r.read(obj+0x16530, '<B')[0]:
            stats['disabled'] += 1
        else:
            cfg = r.read(obj+0x16608, '<Q')[0]
            mode = r.read(cfg+0xe94, '<B')[0]
            frame = r.read(r.read(obj+0x16538, '<Q')[0]+8, '<B')[0] if mode == 1 else 0
            if (mode == 1 and not frame) or r.read(obj+0x19638, '<B')[0]:
                stats['gated'] += 1
            else:
                index = r.read(track+0x259, '<B')[0]
                height, width = r.read(obj+0x16524, '<2H')
                cell = map_cell(r.read(track+0x60+index*0x30, '<2f'), (width, height),
                                r.read(cfg+0xe92, '<B')[0], r.read(obj+0x1652e, '<B')[0])
                if cell is None:
                    stats['outside'] += 1
                else:
                    stats['tested'] += 1
                    result = int(bool(r.read(obj+0xaf80+cell, '<B')[0]) and
                                 (mode == 0 or bool(r.read(obj+0xba78+cell, '<B')[0])))
                    stats['palm'] += result
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5e10a8, end=0x5e10a8)
    return stats
