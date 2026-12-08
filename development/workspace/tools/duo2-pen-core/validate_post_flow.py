"""Outer control flow against unchanged reference orchestration with probe stages.

Signal algorithms and report queues are validated separately; these probes test
branch order, timing rollover, reset ordering and retained identity mutations.
"""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_outer_post_hook as ref
 rng=random.Random(2026111001)
 class Runtime(Memory):
  def __init__(self,regions):super().__init__(regions);self.next=0x600000
  def alloc(self,n):p=self.next;self.next+=0x10000;self.regions[p]=bytearray(n);return p
  def symbol(self,name):return {'g_IsPenPressureEnabled':0x400000,'g_dbgInjectedPenId':0x400004}[name]
 for i in range(6000):
  data=bytearray(rng.randbytes(0x1708));out=bytearray(rng.randbytes(0x1d0));source=bytearray(rng.randbytes(0x180));report=rng.randbytes(0x1d0)
  source[0xb0]=i%9;source[0xeb]=int(i%17==0)
  category=rng.choice([0,1,2,5,0xffffffff]);status=int(i%19==0);injected=rng.choice([0,0,rng.randrange(2**32)])
  struct.pack_into('<I',data,0x1658,rng.choice([0,1,2,5]));struct.pack_into('<i',data,0x16c0,rng.choice([-1,0,1,100]))
  cycle=rng.randrange(2**32);struct.pack_into('<I',source,0x18,cycle);struct.pack_into('<I',data,0x1678,(cycle-rng.randrange(4))&0xffffffff)
  struct.pack_into('<f',source,0x70,rng.choice([0,0.001,0.01,1,100,-1,float('nan'),float('inf')]))
  data[0x16ea]=i%3
  q=dict(data=data.hex(),output=out.hex(),source=source.hex(),report=report.hex(),status=status,category=category,injected=injected)
  rt=Runtime({0x100000:data,0x200000:out,0x300000:source,0x400000:bytearray(struct.pack('<II',1,injected))})
  trace=[];speed=[]
  def digital(*a):trace.append('Digital');data[0x16eb]^=0x51
  def zero(*a):trace.append('Zero');out[0x140:0x18d]=report[0x140:0x18d]
  def track(r,obj,src,z,t,current,prepared):
   trace.append('Track');r.write(t,'<I',category);r.mem_write(current,report[:0xc8]);return status
  def estimate(r,obj,src,target):trace.append('Speed');speed.append(bytes(r.mem_read(src,0xc0)));out[0x1ca:0x1cc]=bytes([3,7])
  def manager(*a):
   trace.append('Reports');out[0x123]=report[0x123];out[0x125]=report[0x125];out[0x190:0x199]=report[0x190:0x199];data[0x16eb]^=0x72
  class Track:
   def __init__(self,*a):self.data=bytes(data[0x1048:0x1090])
   def reset(self):trace.append('Reset');self.data=struct.pack('<I',0xabc)+self.data[4:]
  # Reset reads the track config pointer before constructing its state.
  struct.pack_into('<Q',data,0x1050,0x400100);q['data']=data.hex();rt.regions[0x400100]=bytearray(0x30)
  ref.TrackManager=Track
  ref.run_digital_post=digital;ref.run_zero_force=zero;ref.run_track_input=track;ref.run_speed=estimate;ref.run_report_manager=manager
  ref.prepare_zero_force=lambda *a:bytes(0x28)
  ref.make_direct_interpolation=lambda r:(lambda *a,**kw:0,{})
  ref.make_direct_smoothing=lambda r:(lambda *a:0,{})
  ref.run_border=lambda *a:0;ref.run_suspension=lambda *a:0
  ref.run_post_reset=lambda *a:None;ref.run_smoothing_reset=lambda *a:None
  error=None
  try:ref.make_outer_post(rt)[0](0x100000,0x200000,0x300000)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),output=out.hex(),trace=trace,speed=(speed[0].hex() if speed else ''),error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
