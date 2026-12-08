"""Offline track replacement with allocation requested only when needed."""
def replacements(ask,worker,counts):
 import pen_track_manager
 class Track:
  def __init__(self,data,config):self.data=bytearray(data);self.config=bytes(config)
  def request(self,a):
   counts['track_'+a['op']]+=1
   r=ask(worker,dict(data=self.data.hex(),config=self.config.hex(),actions=[a]))
   if 'error' in r:raise ValueError('Rust track rejected input: '+str(r))
   return r['ok'][0]
  def call(self,a):
   r=self.request(a);self.data[:]=bytes.fromhex(r['data']);return r['result']
  def reset(self):return self.call(dict(op='reset'))
  def valid_position(self,x,y):return self.call(dict(op='position',xy=[x,y]))
  def transition(self,source,signal):return self.call(dict(op='transition',source=source.hex(),signal=signal))
  def rate(self,report):report[:]=bytes.fromhex(self.call(dict(op='rate',report=report.hex())))
  def update(self,source,current,allocate):
   a=dict(op='update',source=source.hex(),current=current.hex(),allocation=None)
   response=self.request(a)
   allocation=None
   if response['result']['allocation_calls']:
    allocation=allocate()
    if allocation is not None:
     a['allocation']=allocation.hex();response=self.request(a)
   self.data[:]=bytes.fromhex(response['data']);r=response['result'];current[:]=bytes.fromhex(r['current'])
   if r['report'] is not None:allocation[:]=bytes.fromhex(r['report'])
   return r['status'],r['state'],allocation
 return [(pen_track_manager.TrackManager,Track)]
