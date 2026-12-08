"""Palm lifetime countdown, map decay and posture-state selection."""
from touch_detection_sequence import sequence_gap


def decay_maps(first,second,*,enabled,remaining,previous,current,limit,rows,cols):
    if not enabled or not remaining:
        return first,second,remaining,previous,'idle'
    gap=sequence_gap(previous,current)
    decay=(gap//10)&255
    if gap>limit or remaining<=decay:
        return bytes(len(first)),bytes(len(second)),0,current,'clear'
    if gap<10:
        return first,second,remaining,previous,'waiting'
    remainder=gap%10
    stamp=(current-remainder if remainder<=current else remainder+(current^65535))&65535
    first,second=bytearray(first),bytearray(second)
    for y in range(rows):
        for x in range(cols):
            i=y*72+x
            if first[i]:
                if first[i]>decay:
                    first[i]=(first[i]-decay)&255
                else:
                    first[i]=second[i]=0
    return bytes(first),bytes(second),(remaining-decay)&255,stamp,'decay'


def palm_state(current,previous,remaining,duration,pen,source,configured):
    if remaining:
        remaining=max(duration-sequence_gap(previous,current),0)
    active=int(pen==1 or bool(remaining) or (source==1 and configured==1))
    return remaining,active
