"""Private bounded feature bridge; trig uses the replay's existing host convention."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_model_features import model_features_samples


def install_reference_model_features(runtime):
    stats = {'calls': 0, 'axes': {}, 'shifts': {}}

    def replace(uc, address, size, unused):
        aux, output, extra = (uc.reg_read(reg) for reg in
                             (arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3))
        axis = uc.reg_read(arm.UC_ARM64_REG_W4)
        if axis not in (0, 1):
            raise ValueError('Unverified feature axis')
        shift = runtime.read(aux + 0xe62 + axis, '<b')[0]
        slope_start = aux + 0x8b0 + axis*72 + (shift+3)*8
        moment_center = ((shift+4+128)%256)-128
        moment_start = aux + 0x8b0 + axis*72 + (moment_center-2)*8
        if any(start<aux or start+size>aux+0xf00 for start,size in ((slope_start,24),(moment_start,40))):
            raise ValueError('Feature samples escape bounded auxiliary storage')
        # Stock stores features inside the auxiliary object, but outside its
        # input spans. Reject actual input overlap, not object containment.
        inputs = ((aux + 0x860 + axis * 40, 40), (slope_start,24), (moment_start,40),
                  (aux + 0xdf0 + axis * 8, 8), (aux + 0xe00 + axis * 8, 8),
                  (aux + 0xe54 + axis, 1), (aux + 0xe60 + axis, 1),
                  (aux + 0xe62 + axis, 1), (aux + 0xe64 + axis, 1),
                  (extra + axis * 8, 8))
        if any(max(output, start) < min(output + 112, start + length)
               for start, length in inputs):
            raise ValueError('Unverified aliased feature output')
        shift = runtime.read(aux + 0xe62 + axis, '<b')[0]
        values = model_features_samples(
            runtime.read(aux + 0x860 + axis * 40, '<5d'),
            runtime.read(slope_start, '<3d'), runtime.read(moment_start, '<5d'),
            runtime.read(aux + 0xdf0 + axis * 8, '<d')[0],
            runtime.read(aux + 0xe00 + axis * 8, '<d')[0],
            runtime.read(aux + 0xe64 + axis, '<b')[0],
            runtime.read(aux + 0xe54 + axis, '<b')[0],
            runtime.read(aux + 0xe60 + axis, '<B')[0],
            runtime.read(extra + axis * 8, '<d')[0])
        for index, value in values.items():
            runtime.write(output + index * 8, '<d', value)
        stats['calls'] += 1
        for field, value in (('axes', axis), ('shifts', shift)):
            key = str(value)
            stats[field][key] = stats[field].get(key, 0) + 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672a00, end=0x672a00)
    return stats
