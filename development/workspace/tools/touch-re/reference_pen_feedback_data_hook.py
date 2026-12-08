"""Pen feedback eligibility and retained payload state, excluding transport."""
from unicorn import UC_HOOK_CODE, arm64_const as arm


def feedback_instance(r):
    obj = r.read(0xC2E080, '<Q')[0]; guard = r.read(0xC2E078, '<Q')[0]
    if not r.read(guard, '<B')[0] & 1:
        for off in range(0x270, 0x319, 24): r.write(obj + off, '<3Q', obj + off + 8, 0, 0)
        r.write(obj + 0x330, '<Q', 0); r.write(obj + 0x340, '<Q', 0); r.write(guard, '<B', 1)
    return obj


def run_feedback_data(r, address, args):
    obj, source, extra = args[:3]
    get = lambda p, fmt: r.read(p, fmt)[0]
    if address == 0x360818:
        feedback = feedback_instance(r)
        return (get(obj + 0x34A8, '<I') >> (source & 31)) & 1 if get(feedback + 0x25B, '<B') else 0
    if address != 0x2F6DC0: raise ValueError('unsupported pen feedback entry')
    for target, origin, size in ((0x178,0,4),(0x194,28,1),(0x196,30,1),(0x17C,4,4),(0x195,29,1)):
        r.uc.mem_write(obj + target, bytes(r.uc.mem_read(source + origin, size)))
    if not get(obj + 0x348, '<B'):
        r.write(obj + 0x15D, '<B', get(obj + 0x15D, '<B') | 4); return
    for target, origin in ((0x1C5,5),(0x1C4,4),(0x1C3,3)):
        r.write(obj + target, '<B', get(extra + origin, '<B'))
    if not get(0xD20B40, '<B') & 1: raise ValueError('feedback requires initialized pen manager singleton')
    r.uc.mem_write(obj + 0x1C0, bytes(r.uc.mem_read(0xD1D630 + 0x350C, 2)))
    for target, origin in ((0x1C2,2),(0x1C6,6),(0x1C9,9),(0x1CA,10),(0x1CB,11)):
        r.write(obj + target, '<B', get(extra + origin, '<B'))
    for target, origin in ((0x1B8,399),(0x1B0,0x187),(0x1A9,0x180),(0x1A1,0x178)):
        r.uc.mem_write(obj + target, bytes(r.uc.mem_read(obj + origin, 8)))
    if not get(get(0xC2DF88, '<Q'), '<B') & 1: raise ValueError('feedback requires initialized configuration')
    cfg = get(get(0xC2DF90, '<Q'), '<Q')
    bits = get(obj + 0x1C7, '<H') | 0x252
    if get(cfg + 0xA062, '<B'): bits |= 0x100
    if get(obj + 0x178, '<I'): bits |= 0x81
    if get(obj + 0x194, '<B') != 255: bits |= 8
    if get(obj + 0x1C6, '<B'): bits |= 0x800
    if get(obj + 0x196, '<B'): bits |= 0x20
    if get(obj + 0x1C5, '<B') != 255: bits |= 0x400
    r.write(obj + 0x1C7, '<H', bits)
    r.write(obj + 0x19C, '<B', get(obj + 0x19C, '<B') | 2)


def install_reference_pen_feedback_data(r):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, 'UC_ARM64_REG_X' + str(i))) for i in range(3)]
        value = run_feedback_data(r, address, args)
        if value is not None: uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats['calls'] += 1; uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x360818,0x2F6DC0):r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
