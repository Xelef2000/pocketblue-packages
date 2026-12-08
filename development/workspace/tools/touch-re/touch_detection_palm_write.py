"""Palm-map raster writes selected by connected-component labels."""


def cells(bounds, shift, label_at, parent_of, wanted):
    left, top, right, bottom = bounds
    shift &= 31
    for y in range(top,bottom+1):
        for x in range(left,right+1):
            if parent_of(label_at(x,y)) == wanted:
                yield (y >> shift)*72+(x >> shift)
