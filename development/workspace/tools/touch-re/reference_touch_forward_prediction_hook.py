"""Private pinned bridge for the forward edge decision leaf."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_forward_prediction import forward_candidate


def calculate(r, obj, output, source):
    cfg = r.read(0xd2e3f0, '<Q')[0]
    bounds = r.read(obj+0x1a0, '<Q')[0]
    state = dict(position=r.read(obj, '<2f'), predicted=r.read(obj+0x20, '<2f'),
                 current=r.read(obj+0x38, '<2f'), previous=r.read(obj+0x28, '<2f'),
                 rectangle=r.read(obj+0x1d8, '<4f'), status=r.read(obj+0xd4, '<I')[0])
    accepted, candidate, branches = forward_candidate(state, r.read(bounds+0x18, '<2f'),
        *r.read(cfg+0x24, '<2f'), source, r.read(output, '<2f'))
    r.write(output, '<2f', *candidate)
    return accepted, branches


def install_reference_touch_forward_prediction(r):
    stats = dict(calls=0, accepted=0, branches={})
    def replace(uc, address, size, unused):
        accepted, branches = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0),
            uc.reg_read(arm.UC_ARM64_REG_X1), uc.reg_read(arm.UC_ARM64_REG_W2) & 255)
        stats['calls'] += 1
        stats['accepted'] += int(accepted)
        for branch in branches:
            stats['branches'][branch] = stats['branches'].get(branch, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_W0, int(accepted))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ca2bc, end=0x5ca2bc)
    return stats
