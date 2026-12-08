"""Initialize track fields while retaining native deque cleanup and manager getters."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_initialize import initial_fields, final_fields


def install_reference_touch_track_initialize(r):
    stats = dict(calls=0, sources={}, small=0, initial_small=0, irregular=0)
    def bridge(uc, address, size, unused):
        def get(n):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(n)))
        def put(n, value):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(n)), value)
        if address == 0x5ca590:
            obj, report = get(0), get(1)
            radius = r.read(r.read(0xd2e3d0, '<Q')[0]+0x56, '<B')[0]
            r.uc.mem_write(obj, initial_fields(bytes(r.uc.mem_read(obj, 0x1f0)),
                bytes(r.uc.mem_read(report, 64)), get(4), get(5), radius))
            for reg, value in ((19,obj),(20,report),(21,get(6)),(22,get(3)),(23,get(2)),(26,get(2)&255)):
                put(reg, value)
            sp = uc.reg_read(arm.UC_ARM64_REG_SP)
            r.uc.mem_write(sp, bytes(48))
            put(0, obj+0x110)
            put(1, sp)
            stats['calls'] += 1
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x5ca6a0)
        else:
            obj, report, source = get(19), get(20), get(23)&255
            config = r.read(0xd2e3c8, '<Q')[0]
            limit = r.read(config+(7 if source else 4), '<B')[0]
            out = final_fields(bytes(r.uc.mem_read(obj, 0x1f0)), bytes(r.uc.mem_read(report, 64)),
                source, get(22), get(21), get(0), limit)
            r.uc.mem_write(obj, out)
            stats['sources'][source] = stats['sources'].get(source, 0)+1
            stats['small'] += out[0x10a]
            stats['initial_small'] += out[0x142]
            stats['irregular'] += out[0x141]
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x5ca808)
    for address in (0x5ca590, 0x5ca6c8):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
