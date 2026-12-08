"""Complete bounded manager flow over owned processing/postprocessing and state.

Initialization and private data remain external. Hardware feedback transport is
explicitly disabled in this recorded fixture; persistence uses the supplied
memory-only replay storage provider.
"""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_process_flow_hook import make_process_flow
from reference_pen_outer_post_hook import make_outer_post
from reference_pen_manager_prepare_hook import run_manager_prepare
from reference_pen_manager_identity_hook import run_identity
from reference_pen_recent_history_hook import run_recent
from reference_pen_manager_output_hook import update_reporter
from reference_pen_manager_stats_hook import run_manager_stats
from reference_pen_manager_feedback_hook import make_manager_feedback
from reference_pen_feedback_data_hook import feedback_instance
from reference_pen_manager_persistence_hook import run_persistence


def handle_detection(r,obj,out):
    mode=r.read(obj+0x58,'<B')[0]
    if mode>8:raise ValueError('detection mode outside bounded processing state')
    r.write(out+0xB0,'<B',mode)
    r.uc.mem_write(out+0xD0,bytes(r.uc.mem_read(obj+0x5C+mode*4,4)))
    r.uc.mem_write(out+0xD4,bytes(r.uc.mem_read(obj+0x80+mode*4,4)))


def make_manager_flow(r):
    process=make_process_flow(r);post,reset_post,post_stats=make_outer_post(r)
    feedback=make_manager_feedback(r);clock=r.alloc(16)
    stats=dict(calls=0,processed=0,lifts=0,disabled=0)
    get=lambda p,fmt:r.read(p,fmt)[0]
    def run(obj,source,enabled):
        stats['calls']+=1;enabled&=1
        if not enabled and not get(source+0x1350,'<B'):
            stats['disabled']+=1;return
        # The native manager has a 0x170-byte frame. The processing adapter
        # preserves a retained ABI pointer into a deeper ephemeral output slot.
        entry_sp=r.uc.reg_read(arm.UC_ARM64_REG_SP)
        r.uc.reg_write(arm.UC_ARM64_REG_SP,entry_sp-0x170)
        try:
            run_manager_prepare(r,0x361554,[obj,source])
            history=get(obj+0x34F8,'<Q')
            if not get(source+0x1350,'<B'):
                run_identity(r,0x687964,[history,get(obj+0x1F8,'<I')])
                if get(obj+0x350E,'<B') and get(history+0x168,'<B'):
                    run_identity(r,0x69C2D4,[history+0x2C]);r.write(obj+0x350E,'<B',0)
                process(obj+0x1C40,obj+0x1E0,source);stats['processed']+=1
            else:
                stats['lifts']+=1;r.write(obj+0x350E,'<B',1);r.write(source+0x1350,'<B',0)
                run_manager_prepare(r,0x3617EC,[obj,source]);handle_detection(r,obj+0x1C40,obj+0x1E0)
                r.write(feedback_instance(r)+0x25B,'<B',0)
                if not enabled:return
            post(obj+0x530,obj+0x35C,obj+0x1E0)
            identity,protocol=r.read(obj+0x474,'<2I') if get(obj+0x482,'<B') else (0,0)
            run_recent(r,0x687684,[history,identity,protocol])
            update_reporter(r,obj)
            if get(obj+0x483,'<I')==4:r.write(history+0x142,'<B',1)
            local=get(obj+0x47C,'<B')
            if local!=255:
                r.write(obj+0x3508,'<I',1);run_identity(r,0x6876A0,[history,local])
            run_identity(r,0x361D64,[obj])
            run_manager_stats(r,0x361E48,obj)
            run_manager_stats(r,0x362AEC,obj,source)
            run_manager_stats(r,0x362C38,obj)
            r.write(history+0x168,'<B',0)
            # TimerEos::End has no retained state; only its diagnostic duration
            # result is consumed by disabled native logging. Preserve clock sampling.
            if 'clock_gettime' not in r.callbacks:raise ValueError('manager requires explicit replay clock')
            r.callbacks['clock_gettime'](1,clock)
            feedback(obj,source)
            run_persistence(r,obj,get(source+0x14,'<I'))
        finally:r.uc.reg_write(arm.UC_ARM64_REG_SP,entry_sp)
    return run,stats


def install_reference_pen_manager_flow(r):
    run,stats=make_manager_flow(r)
    def replace(uc,address,size,unused):
        run(*(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3)))
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,replace,begin=0x360C84,end=0x360C84)
    return stats
