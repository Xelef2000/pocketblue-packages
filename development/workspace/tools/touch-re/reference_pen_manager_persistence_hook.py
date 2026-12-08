"""Recent-pen persistence policy using the explicitly supplied replay storage sink."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_stats_counters_hook import run_stats


def run_persistence(r, obj, cycle):
    get=lambda p,fmt:r.read(p,fmt)[0]
    history=get(obj+0x34F8,'<Q');count=get(history+0x3C,'<I');cycle&=0xFFFFFFFF
    if get(obj+0x3500,'<I')>=count or (cycle-get(obj+0x3504,'<I'))&0xFFFFFFFF<=1000:return
    storage=get(obj+0x34D8,'<Q');target=get(get(storage,'<Q')+24,'<Q')
    if target != r._external_address('research_storage_write') or 'research_storage_write' not in r.callbacks:
        raise ValueError('persistence requires the explicit bounded replay storage sink')
    r.callbacks['research_storage_write'](storage,1,history+0x40,241,0)
    r.write(obj+0x3500,'<2I',count,cycle)
    run_stats(r,0x3A9E50,[get(obj+0x3490,'<Q'),history+0x40])


def install_reference_pen_manager_persistence(r):
    stats=dict(calls=0)
    def replace(uc,address,size,unused):
        run_persistence(r,uc.reg_read(arm.UC_ARM64_REG_X0),uc.reg_read(arm.UC_ARM64_REG_X1))
        stats['calls']+=1;uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,replace,begin=0x362D9C,end=0x362D9C)
    return stats
