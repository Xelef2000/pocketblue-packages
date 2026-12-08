"""Offline native interpolation scheduling with shared objects and explicit clocks."""
import struct

def replacements(ask,worker,counts):
 import pen_interpolation_reset
 class Flow:
  def __init__(self,initial,pending,profile,statistics):
   if len(initial)!=0x118:raise ValueError('Expected bounded interpolation state')
   self.data=bytearray(initial);self.data[:0x20]=bytes(0x20);self.pending=list(pending);self.profile=profile;self.statistics=tuple(statistics);self.freed=[]
  def call(self,op,incoming=(),noisy_mode=0,bounds=(0,0,0,0),clock=None,full=False):
   objects=[];ids={}
   def index(v):
    if id(v) not in ids:ids[id(v)]=len(objects);objects.append(v)
    return ids[id(v)]
   pending=list(map(index,self.pending));freed=list(map(index,self.freed));incoming=list(map(index,incoming));profile=self.profile
   q=dict(op=op,data=self.data.hex(),pending=pending,freed=freed,statistics=self.statistics,weight=struct.unpack('<Q',struct.pack('<d',profile.weight if profile else 0.))[0],threshold=profile.pressure_threshold if profile else 0,triangle=profile.triangle_enabled if profile else 0,reports=[v.data.hex() for v in objects],incoming=incoming,noisy=noisy_mode,bounds=bounds,times=[],full=bool(full))
   counts['scheduling_'+op]+=1
   for _ in range(2*len(incoming)+1):
    response=ask(worker,q)
    if 'error' in response:raise ValueError('Rust scheduling rejected snapshot: '+str(response))
    r=response['ok']
    if 'need_clock' not in r:break
    if clock is None or r['need_clock']!=len(q['times'])+1:raise ValueError('Invalid scheduling clock request')
    q['times'].append(clock());counts['scheduling_clock']+=1
   else:raise ValueError('Unbounded scheduling clock requests')
   self.data[:]=bytes.fromhex(r['data']);self.pending=[objects[i] for i in r['pending']];self.freed=[objects[i] for i in r['freed']];self.statistics=tuple(r['statistics'])
   for v,data in zip(objects,r['reports']):v.data[:]=bytes.fromhex(data)
   if 'error' in r['result']:raise ValueError('Rust scheduling rejected state')
   return [objects[i] for i in r['result']['ok']]
  def reset_buffers(self):self.call('buffers')
  def reset_mode(self):self.call('mode')
  def reset_angles(self,full):self.call('angles',full=full)
  def push(self,incoming,*,noisy_mode,bounds,clock):return self.call('push',incoming,noisy_mode,bounds,clock)
 return [(pen_interpolation_reset.PersistentInterpolation,Flow)]
