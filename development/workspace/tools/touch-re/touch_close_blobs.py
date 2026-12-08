"""Close-report grouping with strict binary32 squared-distance comparison."""
import struct
from touch_geometry import f32


def mark_close(reports,count,limit):
    out=bytearray(reports)
    pairs=[]
    tracks=[]
    for i in range(count):
        a=i*0x34
        if reports[a+0x26] not in (1,3):continue
        for j in range(i+1,count):
            b=j*0x34
            if reports[a+0x27]==reports[b+0x27] or reports[b+0x26] not in (1,3):continue
            dx,dy=(f32(x-y) for x,y in zip(struct.unpack_from('<2f',reports,a),struct.unpack_from('<2f',reports,b)))
            if f32(f32(dx*dx)+f32(dy*dy))<limit:
                pairs.append((i,j))
                tracks.extend((reports[a+0x2f],reports[b+0x2f]))
    if len(pairs)>=256:
        # Native's final loop compares a byte index with the halfword count.
        return None,pairs,tracks
    for i,j in pairs:
        source=out[i*0x34+0x27]
        target=out[j*0x34+0x27]
        for k in range(count):
            if out[k*0x34+0x27]==target:out[k*0x34+0x27]=source
        for k in (i,j):
            if out[k*0x34+0x26]==1:out[k*0x34+0x26]=7
    return bytes(out),pairs,tracks
