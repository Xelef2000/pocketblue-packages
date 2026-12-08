"""Per-frame pending-state and palm-class history aging."""


def pending_tick(counter,limit,gate):
    counter=(counter+1)&65535
    reset=counter>=limit
    if reset: counter=0
    return counter,int(counter>=gate),reset


def age_palm_class(kind,previous,age,countdown):
    if kind==5 or (kind!=1 and previous==5 and age>1):
        countdown=(countdown-1)&255
        return (4 if countdown==0 else kind),countdown
    return kind,0
