"""Processing dispatch and mutations against reference orchestration with probe stages.

This checks ordering and owned state, not the substituted signal algorithms.
"""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace(UC_ARM64_REG_SP=31)))
 import reference_pen_process_flow_hook as ref
 rng=random.Random(20261216)
 class Runtime:
  def __init__(self,regions):self.regions=regions;self.uc=self
  def alloc(self,n):self.regions[0x600000]=bytearray(n);return 0x600000
  def buf(self,p):
   for base,b in self.regions.items():
    if base<=p<base+len(b):return b,p-base
   raise ValueError('unexpected test address '+hex(p))
  def read(self,p,f):b,o=self.buf(p);return struct.unpack_from(f,b,o)
  def write(self,p,f,*v):b,o=self.buf(p);struct.pack_into(f,b,o,*v)
  def mem_read(self,p,n):b,o=self.buf(p);return bytes(b[o:o+n])
  def mem_write(self,p,v):b,o=self.buf(p);b[o:o+len(v)]=v
  def reg_read(self,reg):return 0x800190
 for i in range(20000):
  state=bytearray(rng.randbytes(0x169a));out=bytearray(rng.randbytes(0x180));source=bytearray(rng.randbytes(0x1352));cfg=bytearray(rng.randbytes(13));digital=bytearray(rng.randbytes(0x34));beacon=rng.randbytes(16);common=rng.choice([0,1,2,3,0xffffffff])
  mode=i%11;incoming=rng.randrange(11);source[0x12f8]=mode;source[0x18]=incoming;source[0x20]=int(i%13==0);source[0x12e9]=i%3
  struct.pack_into('<I',source,0x12f4,rng.choice([0,1,1,1]));struct.pack_into('<Q',state,0x1548,0x500000)
  for j in range(9):
   for b in (0x5c,0x80):struct.pack_into('<I',state,b+j*4,rng.randrange(7))
   for b in (0x12fc,0x1320):struct.pack_into('<I',source,b+j*4,rng.randrange(7))
  q=dict(state=state.hex(),output=out.hex(),source=source.hex(),cfg=cfg.hex(),digital=digital.hex(),beacon=beacon.hex(),common=common)
  rt=Runtime({0x100000:state,0x200000:out,0x300000:source,0x500000:cfg,0x700000:bytearray(0x148),0xc2e238:bytearray(struct.pack('<Q',0x700000)),0x800000:bytearray(24)})
  trace=[]
  ref.run_initialize=lambda *a:trace.append('Initialize')
  ref.run_no_detection=lambda *a:trace.append('NoDetection')
  ref.run_hover=lambda *a:trace.append('Hover')
  def common_position(*a):trace.append('CommonPosition');struct.pack_into('<I',out,0xd4,common)
  ref.run_common_position=common_position
  def helper(r,address,obj,target,src,process=0):
   if address==0x663508:trace.append('BeaconCopy');state[0x18:0x28]=beacon
  ref.run_beacon_helper=helper
  ref.make_beacon_flow=lambda r:lambda *a:None
  def mag(*a):trace.append('Magnitudes');rt.mem_write(0x600000,digital)
  ref.make_mag_process=lambda r:mag
  ref.make_pressure_flow=lambda r:lambda *a:trace.append('Pressure')
  ref.make_analog_zero_flow=lambda r:lambda *a:trace.append('AnalogZero')
  ref.last_voltage=lambda *a:0
  ref.run_legacy_input=lambda *a:trace.append('Legacy')
  ref.run_process_reset=lambda *a:trace.append('Reset')
  def snr(*a):trace.append('BeaconSnr');return bytes(36)
  ref.run_snr=snr
  error=None
  try:ref.make_process_flow(rt)(0x100000,0x200000,0x300000)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(state=state.hex(),output=out.hex(),trace=trace,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
