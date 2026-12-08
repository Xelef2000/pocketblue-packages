"""Private pinned ABI bridge; independent math replaces the stock stretch body."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_stretch import stretch_contact


def install_reference_touch_stretch(runtime):
    stats = {'calls': 0, 'changed': 0}
    gain = runtime.read(0xe5ee0, '<d')[0]
    offset = runtime.read(0x292378, '<d')[0]

    def replace(uc, address, size, unused):
        report, cfg, inputs = (uc.reg_read(reg) for reg in
                              (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        topology = runtime.read(inputs+0x16, '<B')[0]
        region_axis, region_length = 0, 0.
        if topology == 2:
            projects = runtime.read(runtime.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q')[0]
            project = runtime.read(projects+16, '<Q')[0]
            region_axis = runtime.read(project+0x75, '<B')[0]
            if region_axis not in (0, 1):
                raise ValueError('Unsupported region axis')
            region_length = runtime.read(project+0x18+4*region_axis, '<f')[0]
        xy = runtime.read(report, '<2f')
        result = stretch_contact(xy, runtime.read(report+0x10, '<f')[0],
            coefficients=(runtime.read(cfg+0xc, '<8f'), runtime.read(cfg+0x2c, '<8f')),
            panel_lengths=runtime.read(inputs+8, '<2f'), total_lengths=runtime.read(inputs, '<2f'),
            gap=runtime.read(inputs+0x10, '<f')[0], stitch_axis=runtime.read(inputs+0x14, '<B')[0],
            topology=topology, stitched=runtime.read(inputs+0x17, '<B')[0],
            region_axis=region_axis, region_length=region_length, gain=gain, offset=offset)
        runtime.write(report, '<2f', *result)
        stats['calls'] += 1
        stats['changed'] += int(result != xy)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5d5578, end=0x5d5578)
    return stats
