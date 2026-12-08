"""Line-helper leaf bridges. Queue interpolation/storage is still native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_history_line import line_from_points, from_x, from_y, on_border
from reference_touch_velocity_hook import get_float


def set_line(r, obj, first, second):
    a, b = r.read(first, '<2f'), r.read(second, '<2f')
    thresholds = r.read(r.read(obj, '<Q')[0], '<2f')
    slope, intercept, vertical, fallback = line_from_points(a, b, thresholds, r.read(obj+0x18, '<B')[0])
    r.write(obj+0x10, '<2f', slope, intercept)
    r.write(obj+0x18, '<B', vertical)
    r.write(obj+0x1c, '<f', fallback)
    r.uc.mem_write(obj+0x20, bytes(r.uc.mem_read(first, 8)))
    r.uc.mem_write(obj+0x28, bytes(r.uc.mem_read(second, 8)))


def line_state(r, obj):
    return (*r.read(obj+0x10, '<2f'), r.read(obj+0x18, '<B')[0],
            r.read(obj+0x1c, '<f')[0], r.read(r.read(obj+8, '<Q')[0], '<2f'))


def install_reference_touch_history_line(r):
    stats = dict(set_calls=0, border_calls=0, borders={}, x_calls=0, y_calls=0)
    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address in (0x69d520, 0x69d5b8):
            set_line(r, obj, uc.reg_read(arm.UC_ARM64_REG_X1), uc.reg_read(arm.UC_ARM64_REG_X2))
            stats['set_calls'] += 1
        else:
            args = line_state(r, obj)
            if address == 0x69d62c:
                border = uc.reg_read(arm.UC_ARM64_REG_W1) & 255
                output = on_border(border, *args)
                stats['border_calls'] += 1
                stats['borders'][border] = stats['borders'].get(border, 0)+1
            elif address == 0x69d728:
                output = from_x(get_float(uc, arm.UC_ARM64_REG_S0), *args)
                stats['x_calls'] += 1
            else:
                output = from_y(get_float(uc, arm.UC_ARM64_REG_S0), *args)
                stats['y_calls'] += 1
            r.write(uc.reg_read(arm.UC_ARM64_REG_X8), '<2f', *output)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x69d520, 0x69d5b8, 0x69d62c, 0x69d728, 0x69d78c):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
