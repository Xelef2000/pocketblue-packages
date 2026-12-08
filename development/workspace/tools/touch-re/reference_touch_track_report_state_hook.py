"""Report-state bridges; remaining native call sequencing is preserved."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_report_state import average_area, report_eligibility
from touch_classifier_tree import inside_virtual_area


def drop_report(r, obj, frame, report):
    def field(base, off, fmt):
        return r.read(base+off, '<'+fmt)[0]
    matching = field(0xd2e3d0, 0, 'Q')
    cfg, region = field(obj, 0x1a8, 'Q'), field(obj, 0x1b8, 'Q')
    s = dict(age=field(obj,0x150,'I'), noise=field(0xd2e3c0,0,'B'),
        noise_delay=field(matching,0x5a,'B'), frame_gate=field(frame,0x2b,'B'),
        source_delay=field(cfg,0xe7e if field(frame,2,'B') == 1 else 0xe7c,'H'),
        valid=field(obj,0x156,'B'), source_flag=field(obj,0x14c,'I'),
        pending=field(obj,0x154,'B'), status=field(obj,0xd4,'I'), mode=field(obj,0x10d,'B'),
        kind=field(report,0x26,'B'), source=field(frame,0,'B'), frame_special=field(frame,3,'B'),
        inside=inside_virtual_area(r.read(obj+0x40,'<2f'),r.read(region,'<5B') if region else None))
    enabled, pending, reason = report_eligibility(s)
    r.write(obj+0x155,'<B',enabled)
    r.write(obj+0x154,'<B',pending)
    return reason


def install_reference_touch_track_report_state(r):
    stats = dict(drop_calls=0, reasons={}, area_calls=0, jitter=0, direct=0, status_reset=0, status_preserved=0, age_calls=0)
    def bridge(uc,address,size,unused):
        def get(n):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(n)))
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC,pc)
        obj = get(19)
        if address == 0x5c97bc:
            reason = drop_report(r,get(0),get(1),get(2))
            stats['drop_calls'] += 1
            stats['reasons'][reason] = stats['reasons'].get(reason,0)+1
            jump(uc.reg_read(arm.UC_ARM64_REG_LR))
        elif address == 0x5c7778:
            incoming = r.read(get(20)+0x22,'<H')[0]
            result = average_area(r.read(obj+0x150,'<I')[0],r.read(obj+0x100,'<f')[0],incoming)
            r.write(obj+0xfc,'<H',incoming)
            r.write(obj+0x100,'<f',result)
            stats['area_calls'] += 1
            jump(0x5c77ac)
        elif address == 0x5c7d64:
            cfg = r.read(0xd2e3d8,'<Q')[0]
            active = r.read(cfg+0x9d,'<B')[0] == 1 and r.read(obj+0xd4,'<I')[0] != 1
            stats['jitter' if active else 'direct'] += 1
            if not active:
                r.write(obj,'<Q',uc.reg_read(arm.UC_ARM64_REG_D0))
            jump(0x5c7d90 if active else 0x5c7d9c)
        elif address == 0x5c7da8:
            preserve = r.read(obj+0x10d,'<B')[0] == 2
            if not preserve:
                r.write(obj+0xd4,'<I',2)
                r.write(obj+0xdb,'<B',0)
            stats['status_preserved' if preserve else 'status_reset'] += 1
            jump(0x5c7dc0)
        else:
            r.write(obj+0x150,'<I',(r.read(obj+0x150,'<I')[0]+1)&0xffffffff)
            stats['age_calls'] += 1
            jump(0x5c7ddc)
    for address in (0x5c97bc,0x5c7778,0x5c7d64,0x5c7da8,0x5c7dd0):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
