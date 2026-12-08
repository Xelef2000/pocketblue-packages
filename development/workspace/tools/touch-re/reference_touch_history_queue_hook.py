"""History state/queue writes; native deque growth and call orchestration remain."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_geometry import f32
from reference_touch_backward_prediction_hook import slot_address
from reference_touch_velocity_hook import put_float


def append_pair(r, queue, payload, increment=True):
    begin = r.read(queue+8, '<Q')[0]
    start, count = r.read(queue+0x20, '<2Q')
    r.uc.mem_write(slot_address(r, begin, start+count), payload)
    if increment:
        r.write(queue+0x28, '<Q', count+1)
    return count+1


def install_reference_touch_history_queue(r):
    stats = dict(direction_finished=0, direction_started=0, border=0,
                 older=0, previous=0, seed=0, interpolation=0)
    def replace(uc, address, size, unused):
        if address == 0x69d888:
            queue = uc.reg_read(arm.UC_ARM64_REG_X20)
            payload = struct.pack('<Q', uc.reg_read(arm.UC_ARM64_REG_D8))
            count = append_pair(r, queue, payload)
            uc.reg_write(arm.UC_ARM64_REG_X8, count)
            index = uc.reg_read(arm.UC_ARM64_REG_W22)
            stats['interpolation'] += 1
            if index == uc.reg_read(arm.UC_ARM64_REG_W19):
                resume = 0x69d8c0
            else:
                line = uc.reg_read(arm.UC_ARM64_REG_X21)
                uc.reg_write(arm.UC_ARM64_REG_D0, r.read(line+0x20, '<Q')[0])
                uc.reg_write(arm.UC_ARM64_REG_W22, (index+1) & 0xffffffff)
                resume = 0x69d840
        else:
            obj = uc.reg_read(arm.UC_ARM64_REG_X19)
            queue = obj+0x110
            sp = uc.reg_read(arm.UC_ARM64_REG_SP)
            if address == 0x5c8a50:
                direction = uc.reg_read(arm.UC_ARM64_REG_W0)
                if not direction & 255:
                    r.write(obj+0x10d, '<B', 3)
                    stats['direction_finished'] += 1
                    resume = 0x5c8d98
                else:
                    previous = bytes(r.uc.mem_read(obj+0x28, 8))
                    older = bytes(r.uc.mem_read(obj+0x30, 8))
                    for reg, value in zip((arm.UC_ARM64_REG_W23, arm.UC_ARM64_REG_W24,
                                           arm.UC_ARM64_REG_W25, arm.UC_ARM64_REG_W26),
                                          struct.unpack('<4I', previous+older)):
                        uc.reg_write(reg, value)
                    uc.reg_write(arm.UC_ARM64_REG_W20, direction)
                    r.write(obj+0x10d, '<B', 1)
                    r.write(obj+0x10f, '<B', 1)
                    r.uc.mem_write(sp+32, previous)
                    r.uc.mem_write(sp+40, older)
                    for reg, value in ((arm.UC_ARM64_REG_X0, sp+48), (arm.UC_ARM64_REG_X1, sp+40), (arm.UC_ARM64_REG_X2, sp+32)):
                        uc.reg_write(reg, value)
                    stats['direction_started'] += 1
                    resume = 0x5c8a84
            elif address == 0x5c8ad8:
                count = append_pair(r, queue, bytes(r.uc.mem_read(sp+24, 8)))
                # Restore the live partial arithmetic for use without the math hook.
                bits = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_W23, arm.UC_ARM64_REG_W24,
                                                    arm.UC_ARM64_REG_W25, arm.UC_ARM64_REG_W26)]
                px, py, ox, oy = struct.unpack('<4f', struct.pack('<4I', *bits))
                for reg, value in ((arm.UC_ARM64_REG_S0, ox), (arm.UC_ARM64_REG_S1, oy),
                                   (arm.UC_ARM64_REG_S2, f32(px-ox)), (arm.UC_ARM64_REG_S3, py)):
                    put_float(uc, reg, value)
                uc.reg_write(arm.UC_ARM64_REG_X8, count)
                stats['border'] += 1
                resume = 0x5c8b14
            elif address == 0x5c8bcc:
                payload = struct.pack('<2I', uc.reg_read(arm.UC_ARM64_REG_W25), uc.reg_read(arm.UC_ARM64_REG_W26))
                append_pair(r, queue, payload, increment=False)
                stats['older'] += 1
                # Native next-capacity block increments the count before checking.
                resume = 0x5c8be8
            elif address == 0x5c8c28:
                payload = struct.pack('<2I', uc.reg_read(arm.UC_ARM64_REG_W23), uc.reg_read(arm.UC_ARM64_REG_W24))
                append_pair(r, queue, payload)
                stats['previous'] += 1
                resume = 0x5c8d98
            else:
                payload = struct.pack('<2I', uc.reg_read(arm.UC_ARM64_REG_W21), uc.reg_read(arm.UC_ARM64_REG_W20))
                append_pair(r, queue, payload)
                r.write(obj+0x10d, '<B', 1)
                r.write(obj+0x10f, '<B', 0)
                stats['seed'] += 1
                resume = 0x5c8d98
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (0x5c8a50, 0x5c8ad8, 0x5c8bcc, 0x5c8c28, 0x5c8d60, 0x69d888):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
