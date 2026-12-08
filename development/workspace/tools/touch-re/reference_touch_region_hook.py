"""Shared native region selection, reusing the independent stretch rule."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_stretch import region_for_position


def install_reference_touch_region(r):
    stats=dict(calls=0,joined=0,regions={})
    projects_symbol=r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE')
    def bridge(uc,address,size,unused):
        position=uc.reg_read(arm.UC_ARM64_REG_X0)
        topology=uc.reg_read(arm.UC_ARM64_REG_W1)
        axis,length=0,0.
        if topology==2:
            project=r.read(r.read(projects_symbol,'<Q')[0]+16,'<Q')[0]
            axis=r.read(project+0x75,'<B')[0]
            length=r.read(project+0x18+axis*4,'<f')[0]
        region=region_for_position(r.read(position,'<2f'),topology,axis,length)
        stats['calls']+=1
        stats['joined']+=int(topology==2)
        stats['regions'][region]=stats['regions'].get(region,0)+1
        uc.reg_write(arm.UC_ARM64_REG_X0,region)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5be548,end=0x5be548)
    return stats
