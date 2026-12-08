"""Private adapter for separation/IIR parameter decisions."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_filter_selection import separation_status, iir_parameters


def calculate(r, name, obj, report=0):
    if name == 'separation':
        cfg = r.read(0xd2e3d0, '<Q')[0]
        old = r.read(obj+0x107, '<B')[0]
        status, counter = separation_status(old, r.read(obj+0x10b, '<B')[0],
            r.read(report+0x26, '<B')[0], r.read(report+0x2e, '<B')[0],
            r.read(cfg+0x58, '<B')[0])
        r.write(obj+0x107, '<B', status)
        r.write(obj+0x10b, '<B', counter)
        return old, status
    if name != 'iir_parameters':
        raise ValueError('Unknown selector')
    cfg = r.read(0xd2e420, '<Q')[0]
    old = r.read(obj+0x15a, '<B')[0]
    enabled, alpha = iir_parameters(old, r.read(obj+0x15c, '<f')[0],
        r.read(obj+0x58, '<2f'), r.read(obj+0x107, '<B')[0], r.read(0xd2e3c0, '<B')[0],
        r.read(cfg+12, '<B')[0], *r.read(cfg, '<3f'))
    r.write(obj+0x15a, '<B', enabled)
    r.write(obj+0x15c, '<f', alpha)
    return old, enabled


def install_reference_touch_track_filter_selection(r):
    addresses = {0x5c8604: 'separation', 0x5c86a4: 'iir_parameters'}
    inline = {0x5c76cc: ('separation', 0x5c7778), 0x5c77ac: ('iir_parameters', 0x5c7848)}
    stats = {name: dict(calls=0, transitions=0, enabled=0) for name in addresses.values()}
    stats.update({'inline_'+name: dict(calls=0, transitions=0, enabled=0) for name in addresses.values()})
    def replace(uc, address, size, unused):
        if address in inline:
            name, resume = inline[address]
            old, new = calculate(r, name, uc.reg_read(arm.UC_ARM64_REG_X19), uc.reg_read(arm.UC_ARM64_REG_X20))
            if name == 'separation':
                uc.reg_write(arm.UC_ARM64_REG_W8, new)
            name = 'inline_'+name
        else:
            name = addresses[address]
            resume = uc.reg_read(arm.UC_ARM64_REG_LR)
            old, new = calculate(r, name, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1))
        stats[name]['calls'] += 1
        stats[name]['transitions'] += int(old != new)
        stats[name]['enabled'] += int(new == (3 if name.endswith('separation') else 1))
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (*addresses, *inline):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
