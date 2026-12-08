"""Behavioral preparation bridges; native call sequencing/deque storage remain."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_history_preparation import preparation_route, border_mask, interpolation_count, interpolation_step
from reference_touch_velocity_hook import get_float, put_float


def install_reference_touch_history_preparation(r):
    stats = dict(calls=0, routes={}, masks={}, interpolation_counts={},
                 interpolation_calls=0, interpolation_points=0, interpolation_growth=0)
    def replace(uc, address, size, unused):
        if address == 0x69d7fc:
            stats['interpolation_calls'] += 1
            return
        if address == 0x69d840:
            line = uc.reg_read(arm.UC_ARM64_REG_X21)
            queue = uc.reg_read(arm.UC_ARM64_REG_X20)
            count = uc.reg_read(arm.UC_ARM64_REG_W19)
            accumulated = struct.unpack('<2f', struct.pack('<Q', uc.reg_read(arm.UC_ARM64_REG_D8)))
            point = interpolation_step(r.read(line+0x20, '<2f'), r.read(line+0x28, '<2f'), accumulated, count)
            uc.reg_write(arm.UC_ARM64_REG_D8, struct.unpack('<Q', struct.pack('<2f', *point))[0])
            begin, end = r.read(queue+8, '<2Q')
            start, length = r.read(queue+0x20, '<2Q')
            capacity = (end-begin)*64-1 if end != begin else 0
            grow = start+length == capacity
            for reg, value in ((arm.UC_ARM64_REG_X8, length), (arm.UC_ARM64_REG_X9, begin), (arm.UC_ARM64_REG_X10, start)):
                uc.reg_write(reg, value)
            stats['interpolation_points'] += 1
            stats['interpolation_growth'] += int(grow)
            resume = 0x69d878 if grow else 0x69d888
        else:
            obj = uc.reg_read(arm.UC_ARM64_REG_X0 if address == 0x5c8a3c else arm.UC_ARM64_REG_X19)
            bounds = r.read(r.read(obj+0x1a0, '<Q')[0]+0x18, '<2f')
            current, previous = r.read(obj+0x38, '<2f'), r.read(obj+0x28, '<2f')
            if address == 0x5c8a3c:
                uc.reg_write(arm.UC_ARM64_REG_X19, obj)
                frame = uc.reg_read(arm.UC_ARM64_REG_X1)
                route = preparation_route(r.read(obj+0x10d, '<B')[0], r.read(frame, '<B')[0],
                                          r.read(frame+3, '<B')[0], current, previous, bounds)
                stats['calls'] += 1
                stats['routes'][route] = stats['routes'].get(route, 0)+1
                if route == 'finished':
                    r.write(obj+0x10d, '<B', 3)
                    resume = 0x5c8d98
                elif route == 'direction':
                    resume = 0x5c8a48
                else:
                    put_float(uc, arm.UC_ARM64_REG_S9, bounds[0])
                    put_float(uc, arm.UC_ARM64_REG_S8, bounds[1])
                    if route == 'threshold':
                        resume = 0x5c8c64
                    else:
                        put_float(uc, arm.UC_ARM64_REG_S0, previous[0])
                        uc.reg_write(arm.UC_ARM64_REG_W20, r.read(obj+0x2c, '<I')[0])
                        resume = 0x5c8d24
            elif address == 0x5c8c6c:
                mask = border_mask(current, previous, bounds, get_float(uc, arm.UC_ARM64_REG_S0))
                r.write(obj+0x10e, '<B', mask)
                r.write(obj+0x10d, '<B', 2 if mask else 3)
                stats['masks'][mask] = stats['masks'].get(mask, 0)+1
                resume = 0x5c8d98
            else:
                border = r.read(uc.reg_read(arm.UC_ARM64_REG_SP)+24, '<2f')
                count = interpolation_count(previous, r.read(obj+0x30, '<2f'), border)
                uc.reg_write(arm.UC_ARM64_REG_W21, count & 0xffffffff)
                stats['interpolation_counts'][count] = stats['interpolation_counts'].get(count, 0)+1
                resume = 0x5c8b64 if count >= 1 else 0x5c8b94
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (0x5c8a3c, 0x5c8c6c, 0x5c8b14, 0x69d7fc, 0x69d840):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
