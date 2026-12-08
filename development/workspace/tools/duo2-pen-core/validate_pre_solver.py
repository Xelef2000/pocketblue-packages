"""Phase and trend decisions with state counters and malformed window coverage."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_phase_criteria_hook import run_phase_criteria
 from reference_pen_signal_trend_hook import run_signal_trend
 rng=random.Random(20261225)
 for i in range(30000):
  data=bytearray(rng.randbytes(0xd70));source=bytearray(0x2b5);raw=bytearray(rng.randbytes(0x600));axis=rng.randrange(3) if i%19==0 else rng.randrange(2);peak=rng.randrange(256);threshold=rng.randrange(65536)
  if i%2:
   transmitter=rng.randrange(3) if i%23==0 else rng.randrange(2);selector=rng.randrange(17);bins=[rng.randrange(10) for _ in range(4)];flags=[rng.randrange(4) for _ in range(4)];angle=rng.choice([0,0x7fc00000,struct.unpack('<I',struct.pack('<f',rng.uniform(-5,180)))[0]])
   if axis<2 and transmitter<2:source[0x2b1+transmitter*2+axis]=selector
   if selector<16 and axis<2:
    center=rng.randrange(128);raw[selector*48+(0x300 if axis==0 else 0)+46]=center;peak=(center+rng.randrange(-5,6))&255
   q=dict(op='phase',data=data.hex(),raw=raw.hex(),axis=axis,transmitter=transmitter,selector=selector,bins=bins,flags=flags,peak=peak,threshold=threshold,angle=angle)
   rt=Memory({0x100000:data,0x200000:source,0x300000:raw},{0x200290:(0x300000,)})
   value=None;error=None
   try:value=run_phase_criteria(rt,0x100000,0x200000,bins,axis,transmitter,peak,threshold,struct.unpack('<f',struct.pack('<I',angle))[0],flags)
   except ValueError as e:error=str(e)
  else:
   table=bytearray(64);powers=[rng.randrange(2**32) for _ in range(9)];regions=[[rng.randrange(10),rng.randrange(10,30)] for _ in range(rng.randrange(1,5))];bounds=[[0,20],[0,12]];regions[0]=bounds[1];lookup=[rng.choice([0,1,2,3,255]) for _ in range(35)];topology_stitched=bool(rng.randrange(2));stitched=rng.randrange(4);puc=bool(rng.randrange(2));peak=rng.randrange(40)
   for j,pair in enumerate(regions):struct.pack_into('<2B',table,j*8+6,*pair)
   for j,pair in enumerate(bounds):struct.pack_into('<2B',table,4+j*2,*pair)
   struct.pack_into('<2I',data,0xe8,rng.randrange(7),rng.randrange(7));struct.pack_into('<Q',data,0x248,0x400000);struct.pack_into('<I',data,0x254,int(topology_stitched));struct.pack_into('<I',data,0x240,len(regions));struct.pack_into('<Q',data,0x110,0x800000)
   q=dict(op='trend',data=data.hex(),powers=powers,axis=axis,peak=peak,threshold=threshold,regions=regions,bounds=bounds,lookup=lookup,topology_stitched=topology_stitched,stitched=stitched,puc=puc)
   rt=Memory({0x100000:data,0x300000:bytearray(struct.pack('<9I',*powers)),0x400000:table,0x500000:bytearray(lookup)},{0xc2e258:(0x600000,),0x600002:(len(lookup),),0xc2e970:(0x700000,),0x700008:(0x500000,),0x80097c:(threshold,)})
   value=None;error=None
   try:value=run_signal_trend(rt,0x100000,axis,0x300000,peak,stitched,int(puc))
   except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
