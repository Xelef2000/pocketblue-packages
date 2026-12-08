"""Private bridge for independent CCL scan, grouping and blob construction."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_ccl_scan import scan, sample_cutoff
from reference_touch_cell_grouping_hook import calculate as group

ENCODING_OFFSET = struct.unpack('<f', struct.pack('<I', 0xbf19999a))[0]
ENCODING_STEP = struct.unpack('<f', struct.pack('<I', 0x3b11835d))[0]


def calculate(r, obj, inp, stats=None):
    heat, labels = r.read(inp, '<2Q')
    bounds = r.read(inp+0x34, '<4H')
    # Native skips cutoff evaluation when the outer loop is empty.
    if bounds[1] > bounds[3]:
        return 0
    cutoff = sample_cutoff(r.read(inp+0x28, '<f')[0], ENCODING_OFFSET, ENCODING_STEP)
    xorigin, yorigin = r.read(inp+0x2c, '<2i')
    stride = r.read(inp+0x46, '<H')[0]
    def clear(x, y):
        offset = ((x-xorigin)+(y-yorigin)*stride) & 0xffffffff
        if offset >= 288*288:
            raise ValueError('Label offset outside supported domain')
        r.write(labels+offset, '<B', 0)
    def visit(x, y, sample):
        r.write(inp+0x42, '<H', (r.read(inp+0x42, '<H')[0]+1) & 65535)
        if stats is not None:
            stats['visited'] += 1
        return group(r, obj, inp, x, y, sample, stats)
    return scan(bounds, cutoff, r.read(inp+0x4a, '<B')[0], clear,
                lambda x, y: r.read(obj+0xf0fa+r.read(obj+288*y+x, '<B')[0], '<B')[0],
                lambda x, y: r.read(heat+288*y+x, '<B')[0], visit)


def install_reference_touch_ccl_scan(r):
    stats = dict(calls=0, visited=0, joined=0, linked=0, created=0, errors=0)
    def replace(uc, address, size, unused):
        result = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0),
                           uc.reg_read(arm.UC_ARM64_REG_X1), stats)
        stats['calls'] += 1
        stats['errors'] += int(result != 0)
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5db5cc, end=0x5db5cc)
    return stats
