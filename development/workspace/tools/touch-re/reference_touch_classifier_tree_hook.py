"""Private tree-layout adapter; calls independent thumb math, never native tree."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_classifier_tree import tree_scores, inside_virtual_area
from reference_touch_thumb_hook import calculate as thumb_calculate


def calculate(r, obj, blob):
    cfg = r.read(obj+0x16608, '<Q')[0]
    region = r.read(obj+0xc588, '<Q')[0]
    return tree_scores(
        r.read(blob+0xa0, '<4f'), primary_flag=r.read(blob+0x4d, '<B')[0],
        kind=r.read(blob+0x4e, '<B')[0], penalties=r.read(cfg+0x8d0, '<2f'),
        mode=r.read(obj+0x16580, '<B')[0], bounds=r.read(blob+0x30, '<4H'),
        count=r.read(blob+0x38, '<H')[0],
        signal=r.read(obj+0xc590+4*r.read(blob+0x4c, '<B')[0], '<f')[0],
        small_limits=(*r.read(cfg+0x884, '<2B'), r.read(cfg+0x880, '<f')[0]),
        small_scores=r.read(0x59510, '<4f'), corner=r.read(blob+0x4a, '<B')[0],
        edge=r.read(blob+0x49, '<B')[0],
        thumb=lambda index: thumb_calculate(r, obj, blob, cfg+0x888+index*24),
        virtual_inside=inside_virtual_area(r.read(blob+0x24, '<2f'),
                                          r.read(region, '<5B') if region else None),
        categories=(r.read(blob+0x9a, '<B')[0], r.read(blob+0x9c, '<B')[0]))


def install_reference_touch_classifier_tree(r):
    stats = {'calls': 0, 'paths': Counter()}

    def replace(uc, address, size, unused):
        obj, blob = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1)]
        # Initialization is a host responsibility, not silently emulated here.
        guard = r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
        if not r.read(guard, '<B')[0] & 1:
            raise ValueError('Shared touch state has not been initialized')
        scores, path = calculate(r, obj, blob)
        r.write(blob+0xa0, '<4f', *scores)
        stats['calls'] += 1
        stats['paths'].update(path)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ddb68, end=0x5ddb68)
    return stats
