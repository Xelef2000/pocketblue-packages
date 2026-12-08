"""Compare bounded signal subtraction against the recovered reference, including errors."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_signal_clean_hook import run_signal_clean
 rng=random.Random(20261223)
 for i in range(30000):
  aux=bytearray(rng.randbytes(0xe78));source=bytearray(0x2b5);table=bytearray(64)
  axis=rng.randrange(3) if i%29==0 else rng.randrange(2);transmitter=rng.randrange(3) if i%31==0 else rng.randrange(2)
  selector=rng.randrange(17);center=rng.randrange(11);radius=rng.randrange(7);background=rng.randrange(11);auxiliary=bool(i%2)
  if i%37==0:center=255
  if i%41==0:radius=255
  regions=[[rng.randrange(10),rng.randrange(10,30)] for _ in range(rng.randrange(1,5))];bounds=[[0,20],[0,12]];ant=[rng.choice([0,1,2,3,255]) for _ in range(35)];stitched=bool(rng.randrange(2))
  for j,pair in enumerate(regions):struct.pack_into('<2B',table,j*8+6,*pair)
  for j,pair in enumerate(bounds):struct.pack_into('<2B',table,4+j*2,*pair)
  # The first region shares the base Y bounds in the reference layout.
  regions[0]=bounds[1]
  if axis<2 and transmitter<2:source[0x2b1+transmitter*2+axis]=selector
  q=dict(aux=aux.hex(),axis=axis,transmitter=transmitter,selector=selector,center=center,radius=radius,background=background,auxiliary=auxiliary,regions=regions,bounds=bounds,antenna_regions=ant,stitched=stitched)
  rt=Memory({0x200000:source,0x300000:aux,0x400000:table,0x500000:bytearray(ant)},{0x100248:(0x400000,),0x100254:(int(stitched),),0x100240:(len(regions),),0xc2e258:(0x600000,),0x600002:(len(ant),),0xc2e970:(0x700000,),0x700008:(0x500000,)})
  value=None;error=None
  try:value=run_signal_clean(rt,0x67dce4 if auxiliary else 0x67df18,0x100000,0x200000,0x300000,axis,transmitter,center,radius,background)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(aux=aux.hex(),value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
