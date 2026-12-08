"""Read-only whole tracker frame-input construction audit."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_tracker_frame import tracking_inputs


def install(r):
    stats=dict(calls=0,irregular=0)
    def entry(uc,address,size,unused):
        obj,output,inputs,prepare,matching=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(5))
        read=lambda ptr,fmt:r.read(ptr,fmt)[0]
        general=read(inputs,'<Q');shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        irregular=read(inputs+0x10,'<B')
        expected_prepare,expected_matching=tracking_inputs(bytes(uc.mem_read(general,544)),
            report_count=read(inputs+0x11,'<B'),gate=read(inputs+0x12,'<B'),
            current_source=read(shared+0x24,'<I'),previous_source=read(shared+0x20,'<I'),
            irregular=irregular,regional_count=read(obj+0x2ea8,'<B'),blocked_threshold=read(obj+0x2eac,'<H'))
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual_prepare=bytearray(uc.mem_read(prepare,32))
            actual_matching=bytearray(uc.mem_read(matching,48))
            assert r.read(prepare,'<2Q')==(general+0x20,read(inputs+8,'<Q'))
            assert r.read(matching+8,'<3Q')==(output,obj+0x2e6c,general+0x20)
            actual_prepare[:16]=bytes(16);actual_matching[8:32]=bytes(24)
            assert bytes(actual_prepare)==expected_prepare,('prepare',stats['calls'])
            assert bytes(actual_matching)==expected_matching,('matching',stats['calls'])
            stats['calls']+=1;stats['irregular']+=irregular==1
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5c15fc,end=0x5c15fc)
    return stats
