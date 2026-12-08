"""Three report-coordinate leaves with caller-provided configuration."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import aspect,offset_rotation,crop


def install_reference_touch_coordinate_policy(r):
    stats=dict(aspect=0,aspect_rejected=0,offset=0,rotated=0,crop=0,dropped=0,boundaries={})
    def bridge(uc,address,size,unused):
        args=[uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(5)]
        if address==0x5ea960:
            cfg,report,flag=args[:3]
            x,y,rejected=aspect(*r.read(report,'<2f'),r.read(cfg,'<2f'),r.read(cfg+8,'<2f'),r.read(cfg+24,'<2f'),r.read(cfg+32,'<B')[0])
            if rejected:r.write(flag,'<B',1);r.write(report+0x2d,'<B',0)
            stats['aspect']+=1;stats['aspect_rejected']+=rejected
        elif address==0x5d5450:
            report,cfg=args[:2];rotate,offset=r.read(cfg+20,'<2B')
            x,y=offset_rotation(*r.read(report,'<2f'),r.read(cfg+4,'<2f'),*r.read(cfg+12,'<2f'),rotate,offset)
            stats['offset']+=1;stats['rotated']+=rotate==1
        else:
            report,cfg,lengths,prior,single=args
            x,y,kept,boundary=crop(*r.read(report,'<2f'),r.read(lengths,'<2f'),r.read(cfg+4,'<4f'),r.read(cfg+20,'<f')[0],r.read(cfg+24,'<B')[0],prior&255,single&255)
            uc.reg_write(arm.UC_ARM64_REG_X0,int(kept));stats['crop']+=1;stats['dropped']+=not kept
            stats['boundaries'][boundary]=stats['boundaries'].get(boundary,0)+1
        r.write(report,'<2f',x,y)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5ea960,0x5d5450,0x5d54b4):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
