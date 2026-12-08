"""Eight-bit heat section unpacking and row-stride ingestion."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_raw_heat(r):
    stats=dict(sections=0,full=0,sparse=0,chunks=0,fallback=0,ingested=0,in_place=0,invalid_region=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def read(p,fmt):return r.read(p,fmt)[0]
        obj,source=get(0),get(1)
        result=0
        if address==0x337d0c:
            if not source:uc.reg_write(arm.UC_ARM64_REG_X0,0);uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR));return
            guard=read(0xc2df88,'<Q');region=get(2)&0xffffffff
            if not read(guard,'<B')&1 or region>1 or read(source+6,'<B')!=1 or read(source+7,'<B')!=8:
                stats['fallback']+=1;return
            cfg=read(read(0xc2df90,'<Q'),'<Q');rows,cols=r.read(cfg+region*0x3c+0x3c,'<2H');count=read(source+12,'<I')
            pointer,size=source+16,count
            if count==rows*cols:stats['full']+=1
            else:
                remaining=read(source,'<I')-8;cursor=source+8;chunks=[]
                # Bound parsing to well-formed chunks; unsupported formats stay native.
                while remaining>0 and len(chunks)<1024:
                    offset,length=r.read(cursor,'<2I')
                    dest_offset=(offset+(offset//cols if cols else 0)*(288-cols))&0xffffffff
                    if length+8>remaining or dest_offset+length>0xb468:break
                    chunks.append((dest_offset,cursor+8,length));remaining-=length+8;cursor+=length+8
                if remaining!=0:stats['fallback']+=1;return
                pointer=obj+region*0xecec+0x2164;size=0xb468;r.write(obj+0x1d9d8,'<B',1)
                for offset,data,length in chunks:
                    if length:uc.mem_write(pointer+offset,bytes(uc.mem_read(data,length)))
                stats['sparse']+=1;stats['chunks']+=len(chunks)
            r.write(get(3),'<Q',pointer);r.write(get(4),'<I',size);stats['sections']+=1
        else:
            if read(obj+0x1c,'<B')>=2:result=0x80000018;stats['invalid_region']+=1
            else:
                info=read(obj+0x14,'<Q');dest=info+0x2164;cols,rows=r.read(obj+0x20,'<2H')
                if source!=dest:
                    for row in range(rows):
                        if cols:uc.mem_write(dest+row*288,bytes(uc.mem_read(source+row*cols,cols)))
                else:stats['in_place']+=1
                r.write(read(obj+0x14,'<Q')+0xd0e4,'<B',1);stats['ingested']+=1
        uc.reg_write(arm.UC_ARM64_REG_X0,result);uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x337d0c,0x34f0a0):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
