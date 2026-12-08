"""Private ABI adapters for blob add/merge; all arithmetic independently computed."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_blob_moments import junction_moments, add_moments, union_bounds

STEP = struct.unpack('<f', struct.pack('<I', 0xbb11835d))[0]
FLOOR = struct.unpack('<f', struct.pack('<I', 0x38d1b717))[0]


def add(r, obj, inp, label, x, y, sample):
    capacity = r.read(inp+0x4b, '<B')[0]
    if not 1 <= label <= capacity:
        raise ValueError('Invalid blob label')
    blob = r.read(inp+0x20, '<Q')[0]+(label-1)*0xb0
    delta = junction_moments(r.read(obj+0xc590+sample*4, '<f')[0],
                            r.read(inp+0x28, '<f')[0], STEP, x, y, FLOOR)
    r.write(blob, '<8f', *add_moments(r.read(blob, '<8f'), delta))
    r.write(blob+0x30, '<4H', *union_bounds(r.read(blob+0x30, '<4H'), (x, y, x, y)))
    count = (r.read(blob+0x38, '<H')[0]+1) & 65535
    r.write(blob+0x38, '<2H', count, max(count, r.read(blob+0x3a, '<H')[0]))
    r.write(blob+0x4c, '<B', min(sample, r.read(blob+0x4c, '<B')[0]))


def merge(r, inp, label):
    root = r.read(r.read(inp+0x18, '<Q')[0]+label, '<B')[0]
    capacity = r.read(inp+0x4b, '<B')[0]
    if root == 0 or not 1 <= label <= capacity or root > capacity:
        return 0xffffffff
    base = r.read(inp+0x20, '<Q')[0]
    source, target = base+(label-1)*0xb0, base+(root-1)*0xb0
    r.write(target, '<8f', *add_moments(r.read(source, '<8f'), r.read(target, '<8f')))
    r.write(target+0x30, '<4H', *union_bounds(r.read(source+0x30, '<4H'), r.read(target+0x30, '<4H')))
    r.write(target+0x4c, '<B', min(r.read(source+0x4c, '<B')[0], r.read(target+0x4c, '<B')[0]))
    r.write(source+0x40, '<H', 4)
    r.write(target+0x38, '<H', (r.read(target+0x38, '<H')[0]+r.read(source+0x38, '<H')[0]) & 65535)
    return 0


def create(r, obj, inp, x, y, sample):
    previous = r.read(inp+0x3c, '<h')[0]
    index = ((previous+1+32768) & 65535)-32768
    r.write(inp+0x3c, '<h', index)
    if not 0 <= index < r.read(inp+0x4b, '<B')[0]:
        return 0xffffffff
    label = (r.read(inp+0x48, '<B')[0]+1) & 255
    xorigin, yorigin = r.read(inp+0x2c, '<2i')
    offset = ((x-xorigin)+(y-yorigin)*r.read(inp+0x46, '<H')[0]) & 0xffffffff
    if offset >= 288*288:
        raise ValueError('Label-map offset outside bounded reference domain')
    r.write(inp+0x48, '<B', label)
    r.write(r.read(inp+8, '<Q')[0]+offset, '<B', label)
    blob = r.read(inp+0x20, '<Q')[0]+index*0xb0
    delta = junction_moments(r.read(obj+0xc590+sample*4, '<f')[0],
                            r.read(inp+0x28, '<f')[0], STEP, x, y)
    r.write(blob, '<8f', *delta)
    r.write(blob+0x30, '<4H', x, y, x, y)
    r.write(blob+0x38, '<3H', 1, 1, index)
    r.write(blob+0x40, '<4B', 4, label, label, 0)
    r.write(blob+0x48, '<B', 0)
    r.write(blob+0x4c, '<B', sample)
    return 0


def install_reference_touch_blob_moments(r):
    stats = {'add_calls': 0, 'merge_calls': 0, 'merge_errors': 0,
             'create_calls': 0, 'create_errors': 0}

    def replace(uc, address, size, unused):
        args = [uc.reg_read(reg) for reg in
                (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
                 arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4, arm.UC_ARM64_REG_X5)]
        if address == 0x5e4584:
            add(r, args[0], args[1], args[2] & 255, args[3] & 65535,
                args[4] & 65535, args[5] & 255)
            stats['add_calls'] += 1
        elif address == 0x5e444c:
            result = merge(r, args[1], args[2] & 255)
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
            stats['merge_calls'] += 1
            stats['merge_errors'] += int(result != 0)
        else:
            result = create(r, args[0], args[1], args[2] & 65535, args[3] & 65535, args[4] & 255)
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
            stats['create_calls'] += 1
            stats['create_errors'] += int(result != 0)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x5e4584, 0x5e444c, 0x5e47f8):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
