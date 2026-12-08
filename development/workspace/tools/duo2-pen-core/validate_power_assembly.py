"""Whole power assembly and validity state, including retained-state failure paths."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_direct_power import run_power
 from reference_pen_common_position_hook import run_common_position
 rng=random.Random(20261222)
 for i in range(20000):
  state=bytearray(rng.randbytes(0x169a));output=bytearray(rng.randbytes(0x180));source=bytearray(rng.randbytes(0x1348));raw=bytearray(rng.randbytes(0x600));hover=rng.randrange(4);ring=bool(rng.randrange(2));mode=rng.randrange(9);coeff=[[rng.choice([0,0x3f000000,0x3f800000,0x40000000,0x7fc00000]) for _ in range(2)] for _ in range(2)];cfg=bytearray(0x200)
  source[0x18]=mode;source[7:11]=bytes([0,20,0,29]);struct.pack_into('<2H',state,0x1694,0 if i%23==0 else 21,30)
  for m in range(8):struct.pack_into('<I',source,0x1320+m*4,rng.randrange(7))
  struct.pack_into('<I',state,0x94,rng.randrange(7))
  for j in range(4):source[0x12e4+j]=rng.randrange(17)
  for axis in range(2):
   struct.pack_into('<2I',cfg,0x140+hover*16+axis*8,*coeff[axis])
   for j in range(16):
    center=rng.randrange(21 if axis==0 else 30);struct.pack_into('<bbB',raw,j*0x30+(0x300 if axis==0 else 0)+44,center-4,center+4,center)
  if i%29==0:raw[44]^=1
  source[0x558:0xb58]=raw
  q=dict(op='common' if i%2 else 'assemble',state=state.hex(),output=output.hex(),source=source.hex(),raw=raw.hex(),hover=hover,ring=ring,coefficients=coeff)
  rt=Memory({0x100000:state,0x200000:output,0x300000:source,0x500000:cfg},{0xc2e3a8:(0x400000,),0x400000:(0x500000,),0x800000:(hover,)})
  rt.symbol=lambda name:0x800000;error=None;value=None
  try:
   if i%2:run_common_position(rt,0x100000,0x200000,0x300000)
   else:value=run_power(rt,0x100000,0x200000,0x300000,0x300558,hover,int(ring))
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(state=state.hex(),output=output.hex(),value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
