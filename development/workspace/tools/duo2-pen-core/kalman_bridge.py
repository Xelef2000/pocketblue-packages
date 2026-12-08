"""Offline retained Kalman replacement with exact binary64 snapshot transport."""
import struct

def replacements(ask,worker,counts):
    import pen_position_kalman
    def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
    def number(x):return struct.unpack('<d',struct.pack('<Q',x))[0]
    class RustKalman:
        def __init__(self):self.snapshot=None
        def update(self,xy,counter,measurement):
            counts['position_kalman']+=1
            response=ask(worker,dict(state=self.snapshot,actions=[[list(map(word,xy)),counter,word(measurement)]]))
            if 'error' in response:raise ValueError('Rust Kalman rejected: '+str(response))
            result=response['ok'][0];self.snapshot=result['state']
            if 'error' in result['result']:raise ValueError('Rust Kalman rejected input')
            point,speed=result['result']['ok']
            return tuple(map(number,point)),None if speed is None else number(speed)
    return [(pen_position_kalman.PositionKalman,RustKalman)]
