"""Pinned report-ingestion bridge, ending before the existing velocity boundary."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_ingest import ingest
from reference_touch_velocity_hook import put_float


def install_reference_touch_track_ingest(r):
    stats = dict(calls=0, sources={}, small_paths={}, shape_paths={})
    def bridge(uc, address, size, unused):
        obj, report, frame = [uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in (19,20,21)]
        source = r.read(frame, '<B')[0]
        small = r.read(0xd2e3c8, '<Q')[0]+(7 if source else 4)
        limit, _, streak = r.read(small, '<3B')
        weight, smooth = 0., 0
        if r.read(report+0x30, '<B')[0] == 1:
            cfg = r.read(0xd2e408, '<Q')[0]
            weight = r.read(cfg, '<f')[0]
            smooth = r.read(cfg+4, '<B')[0]
        out, incoming, small_path, shape_path = ingest(bytes(uc.mem_read(obj, 0x1f0)),
            bytes(uc.mem_read(report, 64)), limit, streak, weight, smooth)
        uc.mem_write(obj, out)
        uc.mem_write(report, incoming)
        uc.reg_write(arm.UC_ARM64_REG_X22, source)
        uc.reg_write(arm.UC_ARM64_REG_X8, r.read(obj+0xd4, '<I')[0])
        uc.reg_write(arm.UC_ARM64_REG_X9, r.read(report+0x24, '<H')[0])
        for reg,value in ((arm.UC_ARM64_REG_S8,0.),(arm.UC_ARM64_REG_S10,1.),(arm.UC_ARM64_REG_S11,0.)):
            put_float(uc, reg, value)
        stats['calls'] += 1
        for key,value in (('sources',source),('small_paths',small_path),('shape_paths',shape_path)):
            stats[key][value] = stats[key].get(value,0)+1
        # Retain the native comparison establishing flags for the velocity continuation.
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x5c75c4)
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5c7420, end=0x5c7420)
    return stats
