"""Alternating report buffers, tracker input setup and recent-palm flags."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_tracking_init(r):
    guard=r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
    stats=dict(calls=0,buffers=[0,0],palm_checks=0,recent=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        project,frame,inputs=get(22),get(19),get(20)
        if address==0x5bde98:
            index=(r.read(project+0x482,'<B')[0]+1)&255
            if index>=2:index=0
            r.write(project+0x482,'<B',index)
            report=project+index*0x1f0+0xa0
            r.write(project+0x78,'<Q',project+index*16+0x80)
            r.write(project+index*16+0x80,'<Q',report)
            r.write(report+0x1e4,'<B',255);r.write(report,'<B',0)
            r.write(get(23),'<2Q',report,frame+0xb7b8)
            r.write(inputs+16,'<B',0);r.write(inputs,'<2Q',get(25),get(24)+4)
            r.write(inputs+17,'<B',r.read(get(24),'<B')[0]);r.write(inputs+18,'<B',r.read(get(24)+1,'<B')[0])
            put(25,guard);pc=0x5bdf0c
            stats['calls']+=1;stats['buffers'][index]+=1
        else:
            previous=r.read(get(23)+0x28,'<H')[0];current=get(24)&65535
            gap=(current-previous-(current<previous))&65535
            pc=0x5bdf58 if gap<r.read(project+0x480,'<H')[0] else 0x5bdf68
            stats['palm_checks']+=1;stats['recent']+=pc==0x5bdf58
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5bde98,0x5bdf38):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
