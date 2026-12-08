"""Feature extraction decisions and fields, retaining native callback sites."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_geometry import f32
from touch_feature_policy import center,feature_route,segmentation_levels
from touch_detection_palm_map import unsigned_coordinate
from reference_touch_velocity_hook import get_float,put_float


def install_reference_touch_feature_policy(r,only=None):
    stats=dict(centers=0,pen_checks=0,routes={},large=0,pruned=0,kept=0,segmentation=0,levels=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,heat,blob=get(19),get(20),get(21)
        cfg=r.read(obj+0x16608,'<Q')[0]
        if address==0x5da194:
            r.write(blob+0x24,'<2f',*center(r.read(blob+8,'<2f'),r.read(blob,'<f')[0]))
            for index,off in ((12,0x10),(9,0x18),(11,0x1c)):
                put_float(uc,getattr(arm,'UC_ARM64_REG_S'+str(index)),r.read(blob+off,'<f')[0])
            put(0,blob+0x24)
            pc=0x5da1cc if any(r.read(obj+0x16548,'<2B')) else 0x5da22c
            stats['centers']+=1
        elif address==0x5da1d4:
            pc=0x5da1e4 if get_float(uc,arm.UC_ARM64_REG_S0)<36. else 0x5da22c
            stats['pen_checks']+=1
        elif address==0x5da22c:
            strength=r.read(obj+0xc590+4*r.read(blob+0x4c,'<B')[0],'<f')[0]
            route=feature_route(strength,r.read(blob+0x38,'<H')[0],r.read(cfg+0xb4,'<H')[0],
                r.read(cfg+0xe80,'<H')[0],r.read(cfg+0xe82,'<H')[0],r.read(obj+0x16580,'<B')[0])
            if route=='large': put(8,cfg)
            pc=dict(weak=0x5da138,overflow=0x5da83c,large=0x5da288,normal=0x5da320)[route]
            stats['routes'][route]=stats['routes'].get(route,0)+1
        elif address==0x5da288:
            cfg=get(8)
            r.write(blob+0x2c,'<f',4.5)
            r.write(blob+0x24,'<2f',*center(r.read(blob+8,'<2f'),r.read(blob,'<f')[0],True))
            for off,source,fmt,mask in ((0x9e,0x49c,'H',65535),(0x99,0x4a0,'B',255),(0x9b,0x4a4,'B',255),
                (0x9d,0x4a8,'B',255),(0x98,0x4ac,'B',255),(0x9a,0x4b0,'B',255),(0x9c,0x4b4,'B',255)):
                r.write(blob+off,'<'+fmt,unsigned_coordinate(r.read(cfg+source,'<f')[0])&mask)
            uc.mem_write(blob+0x8c,bytes(uc.mem_read(cfg+0x4b8,8)))
            r.write(blob+0x4d,'<H',0x101)
            r.write(blob+0x94,'<f',2.)
            r.write(blob+0x43,'<B',1)
            pc=0x5da150
            stats['large']+=1
        elif address==0x5da388:
            uc.reg_write(arm.UC_ARM64_REG_Q15,uc.reg_read(arm.UC_ARM64_REG_Q10))
            count=r.read(blob+0x4d,'<B')[0]
            for index in range(count):
                peak=blob+0x50+index*6
                if r.read(peak+4,'<B')[0]!=1: continue
                x,y=r.read(peak,'<2H')
                strength=r.read(obj+0xc590+4*r.read(heat+y*288+x,'<B')[0],'<f')[0]
                if strength<=f32(.04):
                    r.write(peak+4,'<B',0)
                    stats['pruned']+=1
                else:
                    r.write(blob+0x4e,'<B',(r.read(blob+0x4e,'<B')[0]+1)&255)
                    stats['kept']+=1
            pc=0x5da40c
        else:
            area=r.read(blob+0x38,'<B')[0]
            for off in (0x98,0x9a,0x9c): r.write(blob+off,'<2B',1,area)
            strength=r.read(obj+0xc590+4*r.read(blob+0x4c,'<B')[0],'<f')[0]
            levels=segmentation_levels(strength,r.read(cfg+0xf4,'<f')[0],r.read(cfg+0xbc,'<f')[0],
                r.read(blob+0x43,'<B')[0],r.read(blob+0x30,'<4H'),r.read(cfg+0xe8,'<3f'))
            stats['segmentation']+=1
            if levels is None: pc=0x5da4e0
            else:
                r.write(obj+0x16634,'<3f',*levels)
                put(0,obj);put(1,heat);put(2,blob)
                pc=0x5da4d8
                stats['levels']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5da194,0x5da1d4,0x5da22c,0x5da288,0x5da388,0x5da40c):
        if only is None or address in only:
            r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
