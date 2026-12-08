"""Offline angle/report substitutions with demand-driven clock reads."""
from collections import deque
import math
import struct

def replacements(ask,worker,pressure,counts):
    import pen_angle_smoothing,pen_angle_interpolation,pen_interpolation,pen_interpolation_state,pen_pressure
    def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
    def number(x):return struct.unpack('<d',struct.pack('<Q',x))[0]
    def word32(x):return struct.unpack('<I',struct.pack('<f',x))[0]
    def request(q):
        reply=ask(worker,q)
        if 'error' in reply:raise ValueError('Rust angle/report rejected '+q['op'])
        return reply['ok']
    class RustAngle:
        def __init__(self):self.remaining=0;self.previous_unwrapped=65535.;self.previous_output=65535;self.history=deque(maxlen=79)
        def update(self,value,state,threshold):
            counts['angles_smooth']+=1
            r=request(dict(op='smooth',state=[self.remaining,word(self.previous_unwrapped),self.previous_output,list(map(word,self.history))],actions=[[value,state,threshold]]))[0]
            self.remaining,unwrapped,self.previous_output,history=r['state'];self.previous_unwrapped=number(unwrapped);self.history=deque(map(number,history),maxlen=79)
            if 'error' in r['result']:raise ValueError('Rust angle smoothing rejected input')
            return r['result']['ok']
    def gaps(history,value):counts['angles_gaps']+=1;return tuple(request(dict(op='gaps',history=history,value=value)))
    def angle(history,value,mode):
        counts['angles_interpolate']+=1;r,h=request(dict(op='angle',history=history,value=value,mode=mode));return r,tuple(h)
    def report(previous,origin,current,counters):
        counts['report_interpolate']+=1
        xy,p=request(dict(op='report',args=[*[[point[:2],word(point[2])] for point in (previous,origin,current)],counters]));return (*xy,number(p))
    class RustMode:
        def __init__(self,mode=0,previous_mode=0,timestamp_ns=0):self.mode=mode;self.previous_mode=previous_mode;self.timestamp_ns=timestamp_ns
        def update(self,*,valid,pair,category,report_state,prior_category,noisy_mode,report_mode,hold,clock):
            counts['report_mode']+=1
            q=dict(op='mode',state=[self.mode,self.previous_mode,self.timestamp_ns],args=[valid,pair,category,report_state,prior_category,noisy_mode,report_mode,hold],times=[])
            for _ in range(3):
                r=request(q)
                if 'need_clock' in r:
                    if r['need_clock']!=len(q['times'])+1:raise ValueError('invalid clock request')
                    q['times'].append(clock());counts['report_clock']+=1;continue
                self.mode,self.previous_mode,self.timestamp_ns=r['state']
                if 'error' in r['result']:raise ValueError('Rust interpolation mode rejected input')
                return r['result']['ok']
            raise ValueError('excessive Rust clock requests')
    class RustPressure:
        def __init__(self,alpha,threshold):
            if not math.isfinite(alpha) or not 0<=alpha<=1 or not isinstance(threshold,int) or not 0<=threshold<=65535:raise ValueError('invalid pressure smoother configuration')
            self.alpha=struct.unpack('<f',struct.pack('<f',alpha))[0];self.threshold=threshold;self.previous=0
        def update(self,value,state):
            counts['pressure_smooth']+=1
            r=ask(pressure,dict(op='smooth',alpha=word32(self.alpha),threshold=self.threshold,previous=self.previous,actions=[[value,state]]))
            if 'error' in r:raise ValueError('Rust pressure smoother rejected input')
            self.previous=r['ok'][0];return self.previous
    return [(pen_angle_smoothing.AngleSmoother,RustAngle),(pen_angle_interpolation.fill_angle_gaps,gaps),(pen_angle_interpolation.interpolate_angle,angle),(pen_interpolation.interpolate,report),(pen_interpolation_state.InterpolationState,RustMode),(pen_pressure.PressureSmoother,RustPressure)]
