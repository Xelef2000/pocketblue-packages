"""Noise-dependent connected-component threshold and error selection."""


def select_threshold(noise,levels,lower,upper):
    index=0
    while index<len(levels)-1 and noise>=levels[index][1]: index+=1
    value=levels[index][0]
    value=value if value>lower else lower
    return value if value<upper else upper


def error_policy(pixels,limit,last_label,max_blobs):
    if pixels>=limit:return -2001,True
    if last_label>=max_blobs:return -2002,False
    return None,False
