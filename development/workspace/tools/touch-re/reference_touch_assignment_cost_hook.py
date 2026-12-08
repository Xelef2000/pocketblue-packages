"""Pinned assignment input bridge; Hungarian solving/tie resolution remain native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_assignment_cost import assignment_costs, quantize_position


def initialize_costs(r, obj, inputs):
    tracks, detections, costs, marks = r.read(inputs, '<4Q')
    nt, nd, limit = r.read(inputs+0x60, '<2BH')
    # The byte-size layout permits 255; native solver limits are a separate domain.
    a = [r.read(tracks+i*4, '<2H') for i in range(nt)]
    b = [r.read(detections+i*4, '<2H') for i in range(nd)]
    size, matrix = assignment_costs(a, b, limit)
    r.write(obj, '<3B', size, size, size)
    r.write(obj+8, '<2Q', marks, costs)
    if matrix:
        r.write(costs, '<'+str(len(matrix))+'H', *matrix)
        r.uc.mem_write(marks, bytes(len(matrix)))
    return nt, nd, matrix


def quantize_block(r, source, inputs, offset, detected):
    target = r.read(inputs+(8 if detected else 0), '<Q')[0]
    r.write(target+offset, '<2H', *quantize_position(r.read(source, '<2f')))


def install_reference_touch_assignment_cost(r):
    stats = dict(matrix_calls=0, dimensions={}, track_positions=0, detected_positions=0,
                 padded_cells=0, rejected_cells=0)
    def replace(uc, address, size, unused):
        if address == 0x5be8f4:
            nt, nd, matrix = initialize_costs(r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1))
            stats['matrix_calls'] += 1
            key = f'{nt}x{nd}'
            stats['dimensions'][key] = stats['dimensions'].get(key, 0)+1
            stats['padded_cells'] += len(matrix)-nt*nd
            # A valid distance of exactly 100 also has this value; count by gate below.
            inputs = uc.reg_read(arm.UC_ARM64_REG_X1)
            a, b = r.read(inputs, '<2Q')
            limit = r.read(inputs+0x62, '<H')[0]
            from touch_geometry import f32
            for i in range(nt):
                for j in range(nd):
                    dx, dy = (float(y-x) for x, y in zip(r.read(a+i*4, '<2H'), r.read(b+j*4, '<2H')))
                    stats['rejected_cells'] += int(f32(f32(dx*dx)+f32(dy*dy)) > limit)
            resume = uc.reg_read(arm.UC_ARM64_REG_LR)
        else:
            detected = address == 0x5be87c
            offset_reg = arm.UC_ARM64_REG_X24 if detected else arm.UC_ARM64_REG_X26
            index_reg = arm.UC_ARM64_REG_X25 if detected else arm.UC_ARM64_REG_X27
            quantize_block(r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X19),
                           uc.reg_read(offset_reg), detected)
            uc.reg_write(index_reg, uc.reg_read(index_reg)+1)
            stats['detected_positions' if detected else 'track_positions'] += 1
            resume = 0x5be8ac if detected else 0x5be850
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (0x5be8f4, 0x5be820, 0x5be87c):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
