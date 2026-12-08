"""Binary32 covariance accumulation over labeled heat cells."""
from touch_geometry import f32


def accumulate(bounds,label,labels,parents,heat,strengths,total,sum_x,sum_y,visit):
    left,top,right,bottom=bounds
    xx=yy=xy=0.
    if top>bottom:
        return xx,yy,xy
    inverse=f32(1./total)
    center_x,center_y=f32(sum_x*inverse),f32(inverse*sum_y)
    for y in range(top,bottom+1):
        dy=f32(float(y)-center_y)
        for x in range(left,right+1):
            if parents[labels[y*288+x]]!=label:
                continue
            weight=strengths[heat[y*288+x]]
            dx=f32(float(x)-center_x)
            weighted_x=f32(dx*weight)
            xx=f32(xx+f32(dx*weighted_x))
            yy=f32(yy+f32(dy*f32(dy*weight)))
            xy=f32(xy+f32(dy*weighted_x))
            visit(x,y)
    return xx,yy,xy
