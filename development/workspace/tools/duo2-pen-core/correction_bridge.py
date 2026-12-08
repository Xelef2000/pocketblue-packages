"""Offline correction replacements; caller retains manager and calibration state."""
import struct

def replacements(ask,worker,counts):
    import pen_position_correction
    def word(x):return struct.unpack('<I',struct.pack('<f',x))[0]
    def number(x):return struct.unpack('<f',struct.pack('<I',x))[0]
    def request(q):
        counts['correction_'+q['op']]+=1
        response=ask(worker,q)
        if 'error' in response:raise ValueError('Rust correction rejected: '+str(response))
        return response['ok'][0]
    class RustOffset:
        def __init__(self,alpha):
            if not 0<=alpha<=1:raise ValueError('invalid offset alpha')
            self.alpha=number(word(alpha));self.offset=(0.,0.);self.valid=False;self.pending_reset=False
        def update(self,xy,offset,state,*,enabled,hold=False,flag_b8=False,field_b0=0):
            result=request(dict(op='offset',alpha=word(self.alpha),state=[list(map(word,self.offset)),self.valid,self.pending_reset],actions=[[xy,offset,state,enabled,hold,flag_b8,field_b0]]))
            values,self.valid,self.pending_reset=result['state'];self.offset=tuple(map(number,values))
            if 'error' in result['result']:raise ValueError('Rust offset rejected input')
            return tuple(result['result']['ok'])
    class RustJitter:
        def __init__(self,squared_thresholds,counter_limit):
            if not 4<=len(squared_thresholds)<=256 or any(not isinstance(v,int) or not 0<=v<=0xffffffff for v in squared_thresholds) or not isinstance(counter_limit,int) or not 0<=counter_limit<0xffffffff:raise ValueError('invalid jitter configuration')
            self.thresholds=tuple(squared_thresholds);self.limit=counter_limit;self.anchor=self.candidate=(0,0);self.count=0;self.active=False
        def update(self,xy,previous_state,current_state,category,transition_remaining):
            result=request(dict(op='jitter',thresholds=self.thresholds,limit=self.limit,state=[self.anchor,self.candidate,self.count,self.active],actions=[[xy,previous_state,current_state,category,transition_remaining]]))
            anchor,candidate,self.count,self.active=result['state'];self.anchor=tuple(anchor);self.candidate=tuple(candidate)
            if 'error' in result['result']:raise ValueError('Rust jitter rejected input')
            xy,remaining=result['result']['ok'];return tuple(xy),remaining
    return [(pen_position_correction.OffsetCorrection,RustOffset),(pen_position_correction.JitterRestrictor,RustJitter)]
