"""Manager pen feedback payload assembly for the recorded no-transport fixture.

Active hardware transport is rejected; these recordings initialize it disabled.
No device commands are sent by this adapter.
"""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_feedback_data_hook import run_feedback_data, feedback_instance


def send_debug_identity(r, obj, identity):
    identity &= 0xFFFFFFFF
    if r.read(0xD1D620, '<I')[0] == identity:return
    if r.read(obj + 0x25A, '<B')[0]:
        raise ValueError('active feedback transport is outside the recorded offline fixture')
    r.write(obj + 0x79, '<I', identity)
    # Native forced SendDisplayStatesFeedback returns 0x40000002 with transport disabled.
    r.write(0xD1D620, '<I', identity)


def make_manager_feedback(r):
    payload, extra = r.alloc(32), r.alloc(12)
    def run(obj, source):
        get=lambda p,fmt:r.read(p,fmt)[0]
        if not run_feedback_data(r,0x360818,[obj,get(source+0x30,'<I'),0]):return
        r.uc.mem_write(payload,bytes(32));r.uc.mem_write(extra,bytes(12))
        history=get(obj+0x34F8,'<Q')
        identity=get(obj+0x474,'<I') if get(obj+0x482,'<B') else 0
        flags=(1 if get(obj+0x2C4,'<B') else get(obj+0x2C1,'<B')) | (int(get(obj+0x47E,'<B')==2)<<1) | (get(history+0x144,'<B')<<2)
        r.write(payload,'<2I',identity,get(history+0x24,'<I'))
        r.write(payload+28,'<3B',get(obj+0x47C,'<B'),flags&255,get(obj+0x483,'<I')&255)
        for offset,value in ((2,get(obj+0x4E9,'<B')),(3,get(source+0x1351,'<B')),(4,get(source+0x18,'<B')),
                             (5,get(obj+0x527,'<B') if get(obj+0x526,'<B') else 255),(6,get(obj+0x3508,'<I')&255),(11,get(obj+0x47D,'<B'))):
            r.write(extra+offset,'<B',value)
        r.write(obj+0x3508,'<I',0)
        feedback=feedback_instance(r)
        if get(obj+0x474,'<I'):send_debug_identity(r,feedback,get(obj+0x474,'<I'))
        run_feedback_data(r,0x2F6DC0,[feedback,payload,extra])
    return run


def install_reference_pen_manager_feedback(r):
    run=make_manager_feedback(r);stats=dict(calls=0)
    def replace(uc,address,size,unused):
        obj,source=uc.reg_read(arm.UC_ARM64_REG_X0),uc.reg_read(arm.UC_ARM64_REG_X1)
        if address==0x360958:run(obj,source)
        else:send_debug_identity(r,obj,source)
        stats['calls']+=1;uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x360958,0x2FA048):r.uc.hook_add(UC_HOOK_CODE,replace,begin=address,end=address)
    return stats
