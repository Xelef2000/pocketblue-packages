"""Private classifier input layout adapter."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_classifier_input import classifier_input


def calculate(r, obj, blob):
    cfg = r.read(obj+0x16608, '<Q')[0]
    return classifier_input(r.read(blob+0x9e, '<H')[0], r.read(blob+0x98, '<6B'),
                            r.read(blob+0x8c, '<3f'), r.read(cfg+0x10c, '<10B'),
                            r.read(cfg+0x11c, '<10B'), r.read(obj+0x16534, '<B')[0])


def install_reference_touch_classifier_input(r):
    stats = {'calls': 0, 'sentinel': 0}

    def replace(uc, address, size, unused):
        obj, blob, values, masks = [uc.reg_read(reg) for reg in
            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3)]
        features, ignored = calculate(r, obj, blob)
        r.write(values, '<10f', *features)
        r.write(masks, '<10B', *ignored)
        stats['calls'] += 1
        stats['sentinel'] += int(features[9] == 100.)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dc450, end=0x5dc450)
    return stats
