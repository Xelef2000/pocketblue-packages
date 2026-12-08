"""Private adapter for label merging and post-merge blob eligibility."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_blob_labels import resolve_labels
from reference_touch_blob_moments_hook import merge


def calculate(r, obj, inp):
    pair_ptr, root_ptr, blob_ptr = r.read(inp+0x10, '<3Q')
    count = r.read(inp+0x40, '<H')[0]
    last = r.read(inp+0x3c, '<h')[0]
    highest = r.read(inp+0x48, '<B')[0]
    if highest == 255 or count > 65535:
        raise ValueError('Unsupported label count')
    pairs = [r.read(pair_ptr+2*i, '<2B') for i in range(count)]
    r.uc.mem_write(root_ptr, resolve_labels(bytes(r.uc.mem_read(root_ptr, 256)), pairs, last))
    merged = 0
    for label in range(highest+1):
        root = r.read(root_ptr+label, '<B')[0]
        if root in (0, label):
            r.write(root_ptr+label, '<B', label)
        else:
            result = merge(r, inp, label)
            if result:
                return result, merged
            merged += 1
    if count:
        r.uc.mem_write(pair_ptr, bytes(count*2))
    r.write(inp+0x40, '<H', 0)
    r.write(inp+0x49, '<B', 0)
    cfg = r.read(obj+0x16608, '<Q')[0]
    threshold = r.read(cfg+0xc, '<f')[0]
    active = 0
    maximum = r.read(inp+0x44, '<H')[0]
    for index in range(last+1):
        blob = blob_ptr+index*0xb0
        cells = r.read(blob+0x38, '<H')[0]
        if r.read(blob+0x41, '<B')[0] == 0:
            r.write(blob+0x40, '<B', 4)
        elif cells > 2 or (threshold < r.read(obj+0xc590+4*r.read(blob+0x4c, '<B')[0], '<f')[0]
                           and r.read(blob+0x40, '<B')[0] != 5):
            r.write(blob+0x40, '<B', 1)
            active = (active+1) & 255
            maximum = max(maximum, cells)
        else:
            r.write(blob+0x40, '<H', 4)
    r.write(inp+0x49, '<B', active)
    r.write(inp+0x44, '<H', maximum)
    return 0, merged


def install_reference_touch_blob_labels(r):
    stats = {'calls': 0, 'merged': 0, 'errors': 0}

    def replace(uc, address, size, unused):
        obj, inp = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1)]
        result, merged = calculate(r, obj, inp)
        stats['calls'] += 1
        stats['merged'] += merged
        stats['errors'] += int(result != 0)
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5db720, end=0x5db720)
    return stats
