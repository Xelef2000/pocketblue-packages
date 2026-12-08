"""Uncertain cleaner decisions with the native palm lookup callback retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_geometry import f32
from touch_detection_cleaner import candidate, forced_type


def install_reference_touch_detection_cleaner(r):
    stats = dict(calls=0, reasons={}, palm_checks=0, promoted=0, overrides={})
    def bridge(uc, address, size, unused):
        def get(i):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
        def put(i,v):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(i)),v)
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC,pc)
        if address == 0x5e6c00:
            obj, track = get(0), get(1)
            cfg = r.read(obj+0x16608, '<Q')[0]
            index = r.read(track+0x259, '<B')[0]
            kind = r.read(track+0x78+index*0x30, '<I')[0]
            age = r.read(track+0x2c, '<H')[0]
            frame = r.read(obj+0x16538, '<Q')[0]
            flag = r.read(frame+8, '<B')[0]
            posture = r.read(obj+0x16580, '<B')[0]
            blob_flag = r.read(obj+0xcaa1+r.read(track+0x30, '<H')[0]*0xb0, '<B')[0]
            threshold_off = 0xe11 if blob_flag == 1 else 0xe14 if flag else 0xe13 if posture == 1 else 0xe12
            s = dict(kind=kind, age=age, posture=posture, posture_extra=r.read(cfg+0xe0c, '<B')[0],
                     min_age=r.read(cfg+0xe0d, '<B')[0], max_age=r.read(cfg+0xe0e, '<B')[0],
                     history=[r.read(track+0x68+((index+10-i)%10)*0x30, '<4f') for i in range(10)],
                     evidence_threshold=r.read(cfg+(0xe04 if flag else 0xe00), '<f')[0],
                     frame_flag=flag, frame_position=r.read(frame, '<2f'), position=r.read(track, '<2f'),
                     distance_limit=r.read(cfg+0xe08, '<f')[0], contrast_threshold=r.read(cfg+threshold_off, '<B')[0],
                     peak_sum=r.read(track+0x50, '<f')[0], area=r.read(track+0x254, '<H')[0],
                     minimum_area=r.read(cfg+0xe15, '<B')[0])
            accepted, reason = candidate(s)
            stats['calls'] += 1
            stats['reasons'][reason] = stats['reasons'].get(reason, 0)+1
            for i,v in ((19,track),(20,obj),(21,cfg),(22,age),(23,index),(24,kind),(25,track+0x78+index*0x30)):
                put(i,v)
            stats['palm_checks'] += int(accepted)
            jump(0x5e6fe0 if accepted else 0x5e6d90)
        elif address == 0x5e6fec:
            obj, track = get(20), get(19)
            if not get(0)&1 and r.read(track+0x54, '<f')[0] <= 4. and r.read(obj+0xc590+r.read(track+0x36, '<B')[0]*4, '<f')[0] >= f32(.12):
                r.write(get(25), '<I', 2)
                stats['promoted'] += 1
            jump(0x5e6d90)
        else:
            track, cfg, index = get(19), get(21), get(23)
            value, reason = forced_type(get(24), get(22), r.read(track+0x68+index*0x30, '<4f'),
                r.read(track+0x68+((index+9)%10)*0x30, '<4f'), r.read(cfg+0xcb4, '<h')[0],
                r.read(track+0x250, '<H')[0], r.read(cfg+0xe10, '<B')[0], r.read(cfg+0xe0f, '<B')[0])
            stats['overrides'][reason] = stats['overrides'].get(reason, 0)+1
            if value is not None:
                index = r.read(track+0x259, '<B')[0]
                r.write(track+0x78+index*0x30, '<I', value)
            jump(0x5e6ed8)
    for address in (0x5e6c00,0x5e6fec,0x5e6d90):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
