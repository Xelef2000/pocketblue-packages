"""Offline calibrated track-input preparation; calibration is caller supplied."""
import struct

def replacements(ask,worker,counts):
 import pen_track_input
 class Input:
  def __init__(self,data,config,scaled,display,offsets,split):self.data=bytearray(data);self.config=bytes(config);self.scaled=bool(scaled);self.display=bytes(display);self.offsets=tuple(offsets);self.split=bytes(split)
  def call(self,a):
   counts['track_input_'+a['op']]+=1
   q=dict(data=self.data.hex(),config=self.config.hex(),scaled=self.scaled,display=self.display.hex(),offsets=[struct.unpack('<I',struct.pack('<f',v))[0] for v in self.offsets],split=self.split.hex(),actions=[a]);r=ask(worker,q)
   if 'error' in r:raise ValueError('Rust track-input rejected snapshot')
   r=r['ok'][0];self.data[:]=bytes.fromhex(r['data'])
   if 'error' in r['result']:raise ValueError('Rust track-input rejected state')
   return r['result']['ok']
  def translate(self,x,y,relative=False):return tuple(self.call(dict(op='translate',xy=[x,y],relative=bool(relative))))
  def prepare(self,source,zero):return bytearray.fromhex(self.call(dict(op='prepare',source=source.hex(),zero=zero.hex())))
  def finish(self,source):self.call(dict(op='finish',source=source.hex()))
 return [(pen_track_input.TrackInput,Input)]
