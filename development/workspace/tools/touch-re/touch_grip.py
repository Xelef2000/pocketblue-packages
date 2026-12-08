"""Grip region and score decisions for finite coordinates."""


def region(x,y,width,top,short,long,ignored_bottom):
    bottom=long-ignored_bottom-1
    if x<width and y<bottom:return 1
    if x>short-width-1 and y<bottom:return 0
    return 2 if y<top else 3


def update(kind,age,area,initial,counter,which,opposite,blob_count):
    if age==1:initial=int(kind!=0)
    if which==3:return initial,0,kind,'interior'
    if kind in (1,4,5):return initial,counter,kind,'excluded'
    if which in (0,1) and not opposite:return initial,counter,kind,'unpaired'
    score=initial*2+2*int(kind in (2,3))+int(opposite)+4*int(area>(19 if which==2 else 14))+int(blob_count>=3)
    counter=((counter+1)&0xffffffff) if score>=6 else 0
    return initial,counter,(1 if counter>=3 else kind),'promoted' if counter>=3 else 'scored'
