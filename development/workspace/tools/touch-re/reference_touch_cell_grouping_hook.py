"""Private layout bridge; grouping and blob arithmetic are independent."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_cell_grouping import group_cell
from reference_touch_blob_moments_hook import add, create


def calculate(r, obj, inp, x, y, sample, stats=None):
    heat, labels, pairs = r.read(inp, '<3Q')
    xorigin, yorigin = r.read(inp+0x2c, '<2i')
    stride = r.read(inp+0x46, '<H')[0]
    cfg = r.read(obj+0x16608, '<Q')[0]
    vectors = [list(r.read(obj+0xf3cb+4*i, '<4b')) for i in range(4)]

    def offset(u, v):
        value = ((u-xorigin)+(v-yorigin)*stride) & 0xffffffff
        if value >= 288*288:
            raise ValueError('Label map outside bounded domain')
        return value

    def signal(u, v):
        if not (0 <= u < 288 and 0 <= v < 288):
            raise ValueError('Neighbor outside bounded heatmap')
        code = r.read(heat+288*v+u, '<B')[0]
        return r.read(obj+0xc590+4*code, '<f')[0]

    def join(label):
        add(r, obj, inp, label, x, y, sample)
        r.write(labels+offset(x, y), '<B', label)
        if stats is not None:
            stats['joined'] += 1

    def link(a, b):
        count, capacity = r.read(inp+0x40, '<H')[0], r.read(inp+0x3e, '<H')[0]
        if not 0 < capacity <= 4096 or count >= capacity:
            raise ValueError('Unsupported pair storage bounds')
        r.write(pairs+2*count, '<2B', a, b)
        count = (count+1) & 65535
        r.write(inp+0x40, '<H', count)
        if stats is not None:
            stats['linked'] += 1
        if capacity <= count:
            r.write(inp+0x40, '<H', capacity-1)
            return 0xffffffff
        return 0

    def new():
        if stats is not None:
            stats['created'] += 1
        return create(r, obj, inp, x, y, sample)

    result = group_cell(x, y, r.read(inp+0x34, '<4H'), *vectors,
                        r.read(inp+0x4c, '<B')[0] != 0, signal,
                        r.read(cfg+8, '<f')[0],
                        lambda u, v: r.read(labels+offset(u, v), '<B')[0], join, link, new,
                        current_signal=r.read(obj+0xc590+4*sample, '<f')[0])
    for i, vector in enumerate(vectors):
        r.write(obj+0xf3cb+4*i, '<4b', *vector)
    return result


def install_reference_touch_cell_grouping(r):
    stats = {'calls': 0, 'joined': 0, 'linked': 0, 'created': 0, 'errors': 0}
    def replace(uc, address, size, unused):
        obj, inp, x, y, sample = [uc.reg_read(reg) for reg in
            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
             arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4)]
        result = calculate(r, obj, inp, x & 65535, y & 65535, sample & 255, stats)
        stats['calls'] += 1
        stats['errors'] += int(result != 0)
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5e3fa4, end=0x5e3fa4)
    return stats
