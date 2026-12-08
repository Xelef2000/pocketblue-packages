"""Owned palm-map storage and sequence lifetime with explicit classification input."""
from dataclasses import dataclass
from touch_detection_palm_state import decay_maps,palm_state
from touch_detection_palm_write import cells
from touch_detection_palm_map import map_cell


@dataclass(frozen=True)
class PalmProfile:
    enabled: bool
    decay_limit: int
    rows: int
    columns: int
    shift: int
    dimensions: tuple
    spacing: int
    duration: int
    configured: int


class PalmState:
    def __init__(self,profile):
        if not 0<=profile.rows<=39 or not 0<=profile.columns<=72:
            raise ValueError('Invalid palm-map dimensions')
        self.profile=profile
        self.first=bytes(72*39);self.second=bytes(72*39)
        self.map_remaining=0;self.map_previous=0
        self.remaining=0;self.previous=0;self.current=0;self.active=0

    def decay(self,sequence):
        p=self.profile
        self.first,self.second,self.map_remaining,self.map_previous,route=decay_maps(self.first,self.second,
            enabled=p.enabled,remaining=self.map_remaining,previous=self.map_previous,current=sequence,
            limit=p.decay_limit,rows=p.rows,cols=p.columns)
        return route

    def advance(self,sequence,*,pen,source):
        self.current=sequence
        self.remaining,self.active=palm_state(sequence,self.previous,self.remaining,self.profile.duration,
            pen,source,self.profile.configured)
        return self.active

    def observe_palm(self):
        self.previous=self.current;self.remaining=self.profile.duration

    def write(self,bounds,*,label_at,parent_of,wanted,flag,inline=False):
        if not self.profile.enabled and not inline:return 0
        selected=list(cells(bounds,self.profile.shift,label_at,parent_of,wanted))
        if any(i<0 or i>=len(self.first) for i in selected):raise ValueError('Palm write outside storage')
        decay=(self.profile.decay_limit//10)&255
        first,second=bytearray(self.first),bytearray(self.second)
        for i in selected:first[i]=decay;second[i]=flag if inline else flag&1
        self.first,self.second=bytes(first),bytes(second);self.map_remaining=decay
        return len(selected)

    def lookup(self,position):
        i=map_cell(position,self.profile.dimensions,self.profile.spacing,self.profile.shift)
        if i is None:return (0,0)
        if not 0<=i<len(self.first):raise ValueError('Palm lookup outside storage')
        return self.first[i],self.second[i]
