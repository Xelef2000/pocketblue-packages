"""Private layout bridge for independently evaluated topography features."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_topography import run_levels
from reference_touch_ccl_scan_hook import calculate as ccl_scan
from reference_touch_blob_labels_hook import calculate as merge_labels


def calculate(r, obj, heat, blob, stats=None):
    inp, labels, pairs, roots, scratch = (obj+n for n in
        (0x195b0, 0x184d8, 0xeb58, 0x189ba, 0x18aac))
    bounds = r.read(blob+0x30, '<4H')
    r.write(inp, '<5Q', heat, labels, pairs, roots, scratch)
    r.write(inp+0x34, '<4H', *bounds)
    r.write(inp+0x2c, '<2i', *bounds[:2])
    r.write(inp+0x46, '<H', (bounds[2]-bounds[0]+1) & 65535)
    r.write(inp+0x4a, '<3B', r.read(blob+0x41, '<B')[0], 16, 0)
    r.write(inp+0x3e, '<H', 240)

    def reset(threshold):
        r.write(inp+0x44, '<H', 0)
        r.write(inp+0x3c, '<h', -1)
        r.write(inp+0x48, '<H', 0)
        r.write(inp+0x40, '<I', 0)
        r.write(inp+0x28, '<f', threshold)
        r.uc.mem_write(scratch, bytes(0xb00))
        r.uc.mem_write(roots, bytes(240))
    def scan():
        result = ccl_scan(r, obj, inp)
        if stats is not None:
            stats['scans'] += 1
            stats['scan_failures'] += int(result != 0)
        return result
    def merge():
        result, merged = merge_labels(r, obj, inp)
        if stats is not None:
            stats['merged'] += merged
            stats['merge_failures'] += int(result != 0)
        return result
    def record(index):
        r.write(blob+0x98+index*2, '<2B', r.read(inp+0x49, '<B')[0],
                r.read(inp+0x44, '<B')[0])
        if stats is not None:
            stats['completed_levels'] += 1
    return run_levels(r.read(obj+0x16634, '<3f'), reset, scan, merge, record)


def install_reference_touch_topography(r):
    stats = dict(calls=0, scans=0, scan_failures=0, merged=0, merge_failures=0, completed_levels=0)
    def replace(uc, address, size, unused):
        result = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0),
                           uc.reg_read(arm.UC_ARM64_REG_X1),
                           uc.reg_read(arm.UC_ARM64_REG_X2), stats)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5e3d28, end=0x5e3d28)
    return stats
