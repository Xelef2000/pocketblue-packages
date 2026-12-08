"""Padded heat-weighted center with temporary neighbor marks."""
import math
from touch_geometry import f32


def padded_center(labels,heat,parents,strengths,bounds,dimensions,border,label,peak,ratio,baseline):
    labels=bytearray(labels)
    width,height=dimensions
    left,top,right,bottom=bounds
    left,top,right,bottom=left-1,top-1,right+1,bottom+1
    if border==1:
        left,top=max(left,0),max(top,0)
        if right==width: right-=1
        if bottom==height: bottom-=1
    cutoff=f32(peak*ratio)
    sx=sy=total=0.
    selected=padding=marked=0
    def add(x,y,weight):
        nonlocal sx,sy,total
        sx=f32(sx+f32(weight*float(x)))
        sy=f32(sy+f32(weight*float(y)))
        total=f32(total+weight)
    def visit(x,y,right_neighbor,down_neighbor):
        nonlocal selected,padding,marked
        i=y*288+x
        original=labels[i]
        neighbors=([i+1] if right_neighbor else [])+([i+288] if down_neighbor else [])
        if parents[original]==label:
            strength=strengths[heat[i]]
            add(x,y,f32(strength-baseline))
            selected+=1
            if strength>cutoff:
                for neighbor in neighbors:
                    if labels[neighbor]==0:
                        labels[neighbor]=255
                        marked+=1
        elif original==0:
            if any(parents[labels[n]]==label and strengths[heat[n]]>cutoff for n in neighbors):
                labels[i]=255
                original=255
        if original==255:
            strength=strengths[heat[i]]
            if strength>baseline:
                add(x,y,f32(strength-baseline))
                padding+=1
            labels[i]=0
    # Native arithmetic visits the interior, right edge, bottom edge, then corner.
    for y in range(top,bottom):
        for x in range(left,right): visit(x,y,True,True)
    for y in range(top,bottom): visit(right,y,False,True)
    for x in range(left,right): visit(x,bottom,True,False)
    i=bottom*288+right
    original=labels[i]
    if original==255:
        strength=strengths[heat[i]]
        if strength>baseline:
            add(right,bottom,f32(strength-baseline))
            padding+=1
        labels[i]=0
        original=0
    if parents[original]==label:
        add(right,bottom,f32(strengths[heat[i]]-baseline))
        selected+=1
    inverse=f32(1./total) if total else math.copysign(math.inf,total)
    result=tuple(f32(value*inverse) if not math.isnan(value*inverse) else float('nan') for value in (sx,sy))
    return bytes(labels),result,dict(selected=selected,padding=padding,marked=marked)
