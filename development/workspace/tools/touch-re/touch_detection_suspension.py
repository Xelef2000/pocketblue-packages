"""History evidence for moving active detections into delayed reporting."""
import math
import struct
from touch_geometry import f32


def evaluate(track,cfg,posture,frame_position,frame_flag):
    def read(data,off,fmt):return struct.unpack_from('<'+fmt,data,off)[0]
    kind=read(track,0x78+track[0x259]*0x30,'I')
    age=read(track,0x2c,'H')
    if read(track,0x252,'H')!=0:return False,0.,0.,'streak'
    if kind not in (0,2,4):return False,0.,0.,'kind'
    if not cfg[0xe5d]<=age<=cfg[0xe5e]:return False,0.,0.,'age'
    if track[0x256]!=1:return False,0.,0.,'flag'
    count=min(age,10)
    if count>1:count-=1
    sums=[0.,0.,0.]
    for i in range(count):
        off=0x68+((track[0x259]+10-i)%10)*0x30
        for j,value in enumerate(struct.unpack_from('<3f',track,off)):
            sums[j]=f32(sums[j]+value)
    averages=[f32(f32(1./count)*v) for v in sums] if count else [math.nan]*3
    x,background,z=averages
    extra=cfg[0xe62] if posture==1 else 0
    signed16=lambda value:((value+32768)&65535)-32768
    tx=signed16(read(cfg,0xe5a,'h')+extra)
    tz=signed16(read(cfg,0xe58,'h')+extra)
    contrast=read(cfg,0xe61,'b')
    if not ((x>=tx and f32(x-background)>=contrast) or (z>=tz and f32(z-background)>=contrast)):
        return False,x,z,'evidence'
    if frame_flag:
        dx,dy=(f32(a-b) for a,b in zip(frame_position,struct.unpack_from('<2f',track)))
        if f32(f32(dx*dx)+f32(dy*dy))<=cfg[0xe5c]:return False,x,z,'proximity'
    return True,x,z,'palm-check'


def apply_policy(kind,age,consecutive,edge,corner,history_flag,limit,posture,x,z):
    if not edge or (not corner and history_flag==1):
        return (2 if x<=z else 0) if kind==4 else None,min(age,10),'direct'
    if age<((limit+(5 if posture==1 else 0))&255):
        return 4 if consecutive==0 else None,None,'young'
    if kind!=4:return None,6 if age>11 else (age>>1)+1,'delayed'
    return None,None,'keep'
