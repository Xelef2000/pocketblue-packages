"""Weighted centers for active blob peaks, including full-weight ties."""
import struct
from touch_geometry import f32


def active_peak_slots(peaks, count):
    active=[]
    skipped=0
    for i,(_,_,enabled) in enumerate(peaks[:9]):
        if i>=count+skipped:
            break
        if enabled:
            active.append(i)
        else:
            skipped+=1
    return active


def peak_centers(previous, peaks, count, bounds, label, labels, parents, heat, strengths):
    out=bytearray(previous)
    active=active_peak_slots(peaks,count)
    totals={i:[0.,0.,0.] for i in active}
    selected=ties=0
    left,top,right,bottom=bounds
    for y in range(top,bottom+1):
        for x in range(left,right+1):
            if not active or parents[labels[y*288+x]]!=label:
                continue
            best=0x7fffffff
            nearest=[]
            for i in active:
                px,py,_=peaks[i]
                distance=((x-px)**2+(y-py)**2)&0xffffffff
                if distance&0x80000000:
                    distance-=1<<32
                if distance<best:
                    best=distance
                    nearest=[i]
                elif distance==best:
                    nearest.append(i)
            weight=strengths[heat[y*288+x]]
            wx,wy=f32(weight*x),f32(weight*y)
            selected+=int(bool(nearest))
            ties+=int(len(nearest)>1)
            for i in nearest:
                sx,sy,sw=totals[i]
                totals[i]=[f32(wx+sx),f32(wy+sy),f32(weight+sw)]
    empty=0
    for i in active:
        sx,sy,sw=totals[i]
        if sw==0:
            # Nonnegative finite input weights: empty support gives ARM's default NaN.
            struct.pack_into('<2I',out,i*8,0x7fc00000,0x7fc00000)
            empty+=1
        else:
            inverse=f32(1./sw)
            struct.pack_into('<2f',out,i*8,f32(sx*inverse),f32(inverse*sy))
    return bytes(out),dict(active=len(active),selected=selected,ties=ties,empty=empty)
