"""Cycle, irregular-event, gain, noise/pen and scan-time section fields."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_auxiliary import decode_auxiliary


def install_reference_touch_auxiliary_fields(r):
    stats=dict(header=0,irregular=0,gain=0,noise_pen=0,scan=0,errors=0,logging_fallback=0)
    kinds={0x33cd8c:('header',8),0x33d330:('irregular',8),0x33dc80:('gain',4),0x33e1fc:('noise_pen',4),0x33ea34:('scan',None)}
    severity=r.symbol('g_EosTraceLoggingSeverity')
    def bridge(uc,address,size,unused):
        obj,source=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        def read(p,fmt):return r.read(p,fmt)[0]
        kind,length=kinds[address];invalid=read(source+8,'<B')>10 if kind=='scan' else read(source+2,'<H')!=length
        result=0
        if invalid:
            if read(severity,'<i')>1:stats['logging_fallback']+=1;return
            result=0x80000029 if kind in ('header','scan') else 0x80000030;stats['errors']+=1
        else:
            # Copy only the bounded record bytes needed by this fixed handler.
            section={'header':0,'irregular':2,'gain':6,'noise_pen':7,'scan':50}[kind]
            count=read(source+8,'<B') if kind=='scan' else 0
            packet=bytearray(uc.mem_read(source,9+count if kind=='scan' else 4+length))
            packet[0]=section
            values=decode_auxiliary(packet).values
            info=read(obj+0x14,'<Q')
            if kind=='header':
                state,sequence,timestamp=values
                r.write(obj+0x39,'<I',state);r.write(obj+0x3d,'<I',timestamp);r.write(obj+0x34,'<I',sequence)
                r.write(info+0xd808,'<I',timestamp);r.write(info+0xd80c,'<H',sequence);r.write(info+0xd80e,'<2B',state,1)
            elif kind=='irregular':
                r.write(info+0xd814,'<B',values[0]);r.write(info+0xd810,'<I',values[1]);r.write(info+0xd815,'<B',1)
            elif kind=='gain':
                uc.mem_write(info+0x90,bytes(values));r.write(info+0xd848,'<B',values[0])
            elif kind=='noise_pen':r.write(info+0xd84a,'<B',values[0]);r.write(info+0xd849,'<B',values[1])
            else:
                timestamp,windows=values
                r.write(info+0xd818,'<I',timestamp);r.write(info+0xd81c,'<B',len(windows))
                if windows:uc.mem_write(info+0xd81d,bytes(windows))
            stats[kind]+=1
        uc.reg_write(arm.UC_ARM64_REG_X0,result);uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in kinds:r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
