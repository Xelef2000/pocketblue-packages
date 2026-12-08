"""Manager telemetry bookkeeping over owned counter and histogram transitions."""
import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_stats_counters_hook import counter, run_stats


def run_manager_stats(r, address, obj, source=0):
    get = lambda p, fmt: r.read(p, fmt)[0]
    def add(stats, index, value=1): counter(r, stats, index, value)
    if address == 0x362AEC:
        stats = get(obj + 0x3498, '<Q')
        if stats:
            for index, offset in ((31,0x4BE),(30,0x4BA),(2,0x4AA),(13,0x4A6),(15,0x4B6)):
                add(stats,index,get(obj+offset,'<I'))
            for target, fields in (
                (0x3ADF4C,((0x4CB,'B'),(0x4CC,'I'),(0x4D0,'B'))),
                (0x3ADFCC,((0x4A2,'I'),)),
                (0x3ADEE4,((0x4C2,'B'),(0x2C3,'B'))),
                (0x3ADF04,((0x4AE,'B'),(0x4AF,'H'))),
                (0x3ADF34,((0x4B5,'B'),)),
                (0x3AE038,((0x4C3,'I'),(0x4C7,'I'))),
                (0x3AE2C4,((0x4E2,'B'),(0x4E3,'B'),(0x4E4,'B'),(0x4E5,'B')))):
                run_stats(r,target,[stats,*[get(obj+off,'<'+fmt) for off,fmt in fields]])
            run_stats(r,0x3AE174,[stats,get(obj+0x4D9,'<B')],r.read(obj+0x4DA,'<2f'))
            add(stats,0,get(obj+0x324,'<I'));add(stats,1,get(obj+0x328,'<I'))
        r.write(source+0x1351,'<B',get(obj+0x4E8,'<B'))
    elif address == 0x361E48:
        stats=get(obj+0x3490,'<Q')
        if not stats:return
        mode=get(obj+0x2B0,'<I');valid=(mode-2)&0xFFFFFFFF>2 and get(obj+0x2B8,'<I')==1
        if get(obj+0x294,'<I')==11 and valid:add(stats,get(obj+0x254,'<H')>>7)
        value=get(get(obj+0x34F8,'<Q')+0x38,'<I');previous=get(obj+0x34F0,'<I')
        if value>previous:add(stats,32,value-previous);r.write(obj+0x34F0,'<I',value)
        if valid:
            x,y=r.read(obj+0x288,'<2I')
            index=73 if get(obj+0x2D0,'<B') else 70 if 3 in (x,y) else 71 if 6 in (x,y) else 72 if 7 in (x,y) else None
            if index is not None:add(stats,index)
        if get(obj+0x487,'<B'):
            add(stats,74)
            for off,index in ((0x488,75),(0x489,76),(0x48A,77),(0x48B,78)):
                if get(obj+off,'<B'):add(stats,index)
            for i in range(4):add(stats,79+i,get(obj+0x48C+i*4,'<I'))
        add(stats,43,get(obj+0x4D5,'<I'))
        run_stats(r,0x3A9F44,[stats,get(obj+0x4D1,'<H')]);run_stats(r,0x3AA0A0,[stats,get(obj+0x4D3,'<H')])
    elif address == 0x362C38:
        stats=get(obj+0x34A0,'<Q')
        if not stats:return
        changed=False
        def increment(pointer):r.write(pointer+4,'<I',(get(pointer+4,'<I')+1)&0xFFFFFFFF)
        if get(obj+0x4FD,'<B'):
            r.write(obj+0x4FD,'<B',0);changed=True
            desc=get(stats+0xA0,'<Q');bins,end=r.read(desc,'<2Q');last=get(desc+24,'<Q');value=get(obj+0x4F5,'<d')
            size=(end-bins)//8
            if not 1<=size<=256 or last>=size:raise ValueError('invalid curvature histogram fixture')
            if not (get(bins+last*8,'<d')<=value or get(bins,'<d')>value):
                index=next((i for i in range(size-1) if value<get(bins+(i+1)*8,'<d')),0)
                increment(get(desc+32,'<Q')+index*8)
        if get(obj+0x519,'<B'):
            r.write(obj+0x519,'<B',0);changed=True
            desc=get(stats+0x90,'<Q');low,high=r.read(desc,'<2I');value=get(obj+0x515,'<I')
            if low<=value<high:
                step=get(desc+8,'<Q');index=(value-low)//step if step else 0
                if index>=256:raise ValueError('speed histogram index exceeds bounded fixture')
                increment(get(desc+24,'<Q')+index*8)
        if get(obj+0x50D,'<B'):
            r.write(obj+0x50D,'<B',0);changed=True
            desc=get(stats+0x98,'<Q');low,high,step=r.read(desc,'<3d');value=get(obj+0x505,'<d')
            if not (high<=value or low>value):
                if step<=0:raise ValueError('invalid precision histogram step')
                index=0 if math.isnan(value) else int((value-low)/step)
                if not 0<=index<256:raise ValueError('precision histogram index exceeds bounded fixture')
                increment(get(desc+32,'<Q')+index*8)
        if changed:r.write(stats+8,'<B',1)
    else:raise ValueError('unsupported manager telemetry entry')


def install_reference_pen_manager_stats(r):
    stats=dict(calls=0)
    def replace(uc,address,size,unused):
        run_manager_stats(r,address,uc.reg_read(arm.UC_ARM64_REG_X0),uc.reg_read(arm.UC_ARM64_REG_X1))
        stats['calls']+=1;uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x362AEC,0x361E48,0x362C38):r.uc.hook_add(UC_HOOK_CODE,replace,begin=address,end=address)
    return stats
