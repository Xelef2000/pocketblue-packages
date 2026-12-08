"""Offline ring recovery and scalar reset substitutions."""
import struct

def replacements(ask,worker,counts):
 import pen_ring_history,pen_post_resets,pen_smoothing_reset,pen_ring_features
 def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
 def value(v):return struct.unpack('<d',struct.pack('<Q',v))[0]
 def request(q):
  counts['retained_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError(r['error'])
  return r['ok']
 class RingHistory:
  def __init__(self,x=3.,y=3.,remaining=0,recovery=0,force=0):self.x=x;self.y=y;self.remaining=remaining;self.recovery=recovery;self.force=force
  def action(self,a):
   r=request(dict(op='history',x=word(self.x),y=word(self.y),remaining=self.remaining,recovery=self.recovery,force=self.force,actions=[a]))[0];self.x=value(r['x']);self.y=value(r['y']);self.remaining=r['remaining'];self.recovery=r['recovery'];self.force=r['force'];return r['result']
  def reset(self):return self.action(dict(op='reset'))
  def start(self):return self.action(dict(op='start'))
  def missing_signal(self):return self.action(dict(op='missing'))
  def get_history(self):return tuple(map(value,self.action(dict(op='get'))))
  def set_history(self,x,y):return self.action(dict(op='set',x=word(x),y=word(y)))
  def use_history(self):return self.action(dict(op='use'))
  def force_centroids(self):return self.action(dict(op='force'))
  def during_corruption(self):return self.action(dict(op='during'))
  def valid_history(self):return self.action(dict(op='valid'))
 def resetter(op):
  def reset(data):return bytearray.fromhex(request(dict(op=op,data=bytes(data).hex())))
  return reset
 def matrices():return {o:(r,c,list(map(value,v))) for o,r,c,v in request(dict(op='matrices'))}
 def alternate(methods):return request(dict(op='alternate',methods=list(methods)))
 return [(pen_ring_history.RingHistory,RingHistory),(pen_post_resets.digital_reset,resetter('digital')),(pen_post_resets.zero_force_reset,resetter('zero')),(pen_post_resets.border_reset,resetter('border')),(pen_smoothing_reset.smoothing_scalars,resetter('smoothing')),(pen_smoothing_reset.initial_matrices,matrices),(pen_ring_features.alternate_ring,alternate)]
