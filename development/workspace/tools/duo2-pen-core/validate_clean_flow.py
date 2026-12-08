"""Complete tip/ring cleaning, including retained flags and partial error writes."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_clean_flow_hook import run_clean_flow
 rng=random.Random(20261224)
 for i in range(20000):
  aux=bytearray(rng.randbytes(0xe78));source=bytearray(0x2b5);table=bytearray(64);enabled=bytearray(rng.randbytes(2));peaks=bytearray(rng.randrange(30) for _ in range(2))
  source[0x41:0x49]=bytes(rng.randrange(2) for _ in range(8));source[0x2b1:0x2b5]=bytes(rng.randrange(17) for _ in range(4))
  for a in range(2):aux[0xe60+a]=rng.randrange(10);aux[0xe56+a]=rng.randrange(30)
  for j in range(32):aux[j*48+46]=rng.randrange(30)
  regions=[[rng.randrange(10),rng.randrange(10,30)] for _ in range(rng.randrange(1,5))];bounds=[[0,20],[0,12]];regions[0]=bounds[1];ant=[rng.choice([0,1,2,3,255]) for _ in range(35)];stitched=bool(rng.randrange(2));flip=[bool(rng.randrange(2)) for _ in range(2)];swap=bool(rng.randrange(2));force=bool(rng.randrange(2));ring=bool(rng.randrange(2))
  for j,pair in enumerate(regions):struct.pack_into('<2B',table,j*8+6,*pair)
  for j,pair in enumerate(bounds):struct.pack_into('<2B',table,4+j*2,*pair)
  q=dict(op='flow',aux=aux.hex(),source=source.hex(),enabled=list(enabled),peaks=list(peaks),regions=regions,bounds=bounds,antenna_regions=ant,stitched=stitched,flip_axes=flip,swap_axes=swap,force_tip=force,ring=ring)
  rt=Memory({0x200000:source,0x300000:aux,0x400000:table,0x500000:bytearray(ant),0x800000:peaks,0x900000:enabled},{0x100248:(0x400000,),0x100254:(int(stitched),),0x100240:(len(regions),),0xc2e258:(0x600000,),0x600002:(len(ant),),0xc2e970:(0x700000,),0x700008:(0x500000,),0x100d68:(int(force),),0x100d2f:(int(ring),),0x100b6e:tuple(flip),0x100b70:(int(swap),)})
  value=None;error=None
  try:value=run_clean_flow(rt,0x100000,0x200000,0x300000,0x800000,0x900000)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(aux=aux.hex(),enabled=list(enabled),value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
