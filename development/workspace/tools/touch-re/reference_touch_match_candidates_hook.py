"""Detected-contact routing and nearest eligible track selection."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_match_candidates(r):
    stats=dict(reports=0,skipped_reports=0,grouped=0,single=0,tracks=0,skipped_tracks=0,nearest=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        if address==0x5cca18:
            report=get(0);stats['reports']+=1
            if read(report+0x2d,'<B')!=1:pc=0x5cc9f8;stats['skipped_reports']+=1
            else:
                put(1,report)
                if read(report+0x2e,'<B') or read(report+0x26,'<B')==7:pc=0x5cc9f0;stats['grouped']+=1
                else:pc=0x5cca3c;stats['single']+=1
        elif address==0x5c6f00:
            track=get(23);stats['tracks']+=1
            eligible=not read(track+0x108,'<B') and read(track+0xd4,'<I') not in (0,4,5)
            pc=0x5c6f20 if eligible else 0x5c6ef8;stats['skipped_tracks']+=not eligible
        else:
            def value(reg):return struct.unpack('<f',struct.pack('<I',uc.reg_read(reg)))[0]
            if value(arm.UC_ARM64_REG_S0)<value(arm.UC_ARM64_REG_S8):
                put(22,get(23));uc.reg_write(arm.UC_ARM64_REG_Q8,uc.reg_read(arm.UC_ARM64_REG_Q0));stats['nearest']+=1
            pc=0x5c6ef8
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5cca18,0x5c6f00,0x5c6f2c):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
