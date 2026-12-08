"""Offline tip offsets and approximate-angle replacements."""
import struct

def replacements(ask,worker,counts):
 import pen_tip_offset,pen_trig
 def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
 def value(v):return struct.unpack('<d',struct.pack('<Q',v))[0]
 def single(v):return struct.unpack('<f',struct.pack('<I',v))[0]
 def request(q):
  counts['tip_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError('Rust tip rejected input')
  return r['ok']
 def cosine(angle):return single(request(dict(op='cosine',angle=word(angle))))
 def bearing(x,y):return single(request(dict(op='bearing',x=word(x),y=word(y))))
 class Tip:
  def __init__(self,history=None,previous_counter=0,entry_field=50):self.history=list(history) if history is not None else [65535.]*5;self.previous_counter=previous_counter;self.entry_field=entry_field
  def update(self,previous,current,tilt,azimuth,counter,valid,coefficients,tilt_threshold,angle_alpha,tilt_alpha,scale):
   a=dict(previous=list(map(word,previous)),current=list(map(word,current)),tilt=tilt,azimuth=azimuth,counter=counter,valid=bool(valid),coefficients=list(map(word,coefficients)),threshold=word(tilt_threshold),angle_alpha=word(angle_alpha),tilt_alpha=word(tilt_alpha),scale=list(map(word,scale)))
   r=request(dict(op='tip',history=list(map(word,self.history)),counter=self.previous_counter,entry=self.entry_field,actions=[a]))[0];self.history=list(map(value,r['history']));self.previous_counter=r['counter'];self.entry_field=r['entry']
   if 'error' in r['result']:raise ValueError('Rust tip rejected state')
   return tuple(r['result']['ok'])
 return [(pen_tip_offset.TipOffset,Tip),(pen_trig.bearing,bearing),(pen_trig.cosine,cosine)]
