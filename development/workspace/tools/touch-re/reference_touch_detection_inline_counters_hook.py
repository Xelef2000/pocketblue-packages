"""Active inlined detection streak update inside FillTrackLibInput."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_lifecycle import update_counters


def install_reference_touch_detection_inline_counters(r):
    stats = dict(calls=0, kinds={}, reported=0)
    def bridge(uc, address, size, unused):
        def get(i):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
        track = get(20)+get(22)*0x25c+0xf3e0
        index = r.read(track+0x259, '<B')[0]
        kind = r.read(track+0x78+index*0x30, '<I')[0]
        # This inline caller uses truthiness, unlike the standalone byte ABI.
        reported = int((get(25)&0xffffffff) != 0)
        first, second, consecutive = update_counters(kind, *r.read(track+0x250, '<2H'),
                                                    r.read(track+0x34, '<H')[0], reported)
        r.write(track+0x250, '<2H', first, second)
        r.write(track+0x34, '<H', consecutive)
        uc.reg_write(arm.UC_ARM64_REG_X15, 0xf414)
        stats['calls'] += 1
        stats['reported'] += reported
        stats['kinds'][kind] = stats['kinds'].get(kind, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x5df968)
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5dff94, end=0x5dff94)
    return stats
