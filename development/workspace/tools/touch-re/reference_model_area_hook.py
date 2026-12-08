"""Private bridge for independent estimator-area selection."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_model_area import model_area, near_edge_model


def install_reference_model_area(runtime, near_edge=False):
    counts_key = 'models' if near_edge else 'areas'
    stats = {'calls': 0, counts_key: {}, 'stitched': 0, 'borders': {}}

    def replace(uc, address, size, unused):
        obj, aux, output = (uc.reg_read(reg) for reg in
                           (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        count = runtime.read(obj+0x240, '<I')[0]
        if not 1 <= count <= 32:
            raise ValueError('Unverified region count')
        bounds = runtime.read(obj+0x248, '<Q')[0]
        regions = [runtime.read(bounds+i*8+4, '<4B') for i in range(count)]
        stitched = runtime.read(obj+0x254, '<I')[0]
        lookup = ()
        if stitched == 1 and count > 1:
            counts = runtime.read(0xc2e258, '<Q')[0]
            length = runtime.read(counts+2, '<H')[0]
            if length > 256:
                raise ValueError('Unbounded antenna lookup')
            tables = runtime.read(0xc2e970, '<Q')[0]
            table = runtime.read(tables+8, '<Q')[0]
            lookup = bytes(runtime.uc.mem_read(table, length)) if length else ()
            stats['stitched'] += 1
        base = runtime.read(aux+0xe54, '<2B')
        offset = runtime.read(aux+0xe60, '<2B')
        current = tuple((base[a]+offset[a]-4) & 255 for a in (0, 1))
        reference = runtime.read(aux+0xe64, '<2B')
        if near_edge:
            area, border = near_edge_model(current, reference, regions, stitched, lookup,
                                           runtime.read(obj+0xb6e, '<2B'),
                                           runtime.read(obj+0xb70, '<B')[0])
            runtime.write(aux+0xe6c, '<I', border)
            uc.reg_write(arm.UC_ARM64_REG_X0, area)
            stats['borders'][str(border)] = stats['borders'].get(str(border), 0)+1
        else:
            area = model_area(current, reference, regions, stitched, lookup)
            runtime.write(output, '<I', area)
            runtime.write(aux+0xe70, '<I', area)
        stats['calls'] += 1
        key = str(area)
        stats[counts_key][key] = stats[counts_key].get(key, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    address = 0x67f3b4 if near_edge else 0x67f020
    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
