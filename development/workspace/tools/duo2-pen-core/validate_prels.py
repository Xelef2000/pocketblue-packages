"""Whole pre-solver and ring-validation comparisons against unmodified reference glue."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_prels_hook import run_prels,per_axis,ring_validation
 rng=random.Random(20261226)
 for i in range(15000):
  data=bytearray(rng.randbytes(0xd70));source=bytearray(rng.randbytes(0x2b8));raw=bytearray(rng.randbytes(0x600));table=bytearray(64)
  regions=[[rng.randrange(10),rng.randrange(10,30)] for _ in range(rng.randrange(1,5))];bounds=[[0,20],[0,12]];regions[0]=bounds[1];lookup=[rng.choice([0,1,2,3,255]) for _ in range(35)];ts=bool(rng.randrange(2));stitched=rng.randrange(4);peaks=[rng.randrange(30) for _ in range(2)]
  for j,pair in enumerate(regions):struct.pack_into('<2B',table,j*8+6,*pair)
  for j,pair in enumerate(bounds):struct.pack_into('<2B',table,4+j*2,*pair)
  struct.pack_into('<2I',data,0xe8,rng.randrange(7),rng.randrange(7));struct.pack_into('<Q',data,0x248,0x400000);struct.pack_into('<I',data,0x254,int(ts));struct.pack_into('<I',data,0x240,len(regions));struct.pack_into('<Q',data,0x110,0xa00000);struct.pack_into('<Q',data,0x10,0x900000)
  data[0xd68]=rng.randrange(2);mode=rng.randrange(4);vendor=rng.randrange(3);struct.pack_into('<I',data,0xf0,mode);source[0x2b7]=vendor
  settings=bytearray(rng.randbytes(0xb18));profile=bytearray(rng.randbytes(0x130));settings[0x4e1]=rng.randrange(2)
  struct.pack_into('<I',settings,0x97c,rng.choice([0,30000,65536]));threshold=rng.randrange(2**31);angle=rng.uniform(0,180);struct.pack_into('<IfIf',settings,0xb08,threshold,angle,threshold,angle)
  source[0x2b1:0x2b5]=bytes(rng.randrange(17) for _ in range(4));struct.pack_into('<Q',source,0x290,0x300000)
  for a in range(2):
   for t in range(2):
    sel=source[0x2b1+t*2+a]
    if sel<16:raw[sel*48+(0x300 if a==0 else 0)+46]=(peaks[a]+rng.randrange(-4,5))&255
  if i%7==0:source[0x4d:0x26d]=bytes(0x220)
  if i%11==0:profile[:]=bytes(len(profile))
  q=dict(op=['prels','axis','ring'][i%3],data=data.hex(),source=source.hex(),raw=raw.hex(),regions=regions,bounds=bounds,lookup=lookup,topology_stitched=ts,stitched=stitched,peaks=peaks,profile=list(profile),settings=list(settings),axis=rng.randrange(2),peak=peaks[0])
  tip=[rng.uniform(-1,1) for _ in range(2)];ring=[rng.uniform(-1,1) for _ in range(2)];deltas=[rng.randrange(-4,5) for _ in range(2)];tolerance=rng.choice([0.0,1.0,5.0]);struct.pack_into('<f',data,0x20,tolerance);q['data']=data.hex()
  q.update(tip=[struct.unpack('<Q',struct.pack('<d',v))[0] for v in tip],ring=[struct.unpack('<Q',struct.pack('<d',v))[0] for v in ring],deltas=deltas,tolerance=struct.unpack('<I',struct.pack('<f',tolerance))[0],threshold=threshold,angle=struct.unpack('<I',struct.pack('<f',angle))[0])
  rt=Memory({0x100000:data,0x200000:source,0x300000:raw,0x400000:table,0x500000:bytearray(lookup),0x800000:bytearray(peaks),0x900000:profile,0xa00000:settings,0xb00000:bytearray(struct.pack('<2d2d2b',*tip,*ring,*deltas))},{0xc2e258:(0x600000,),0x600002:(len(lookup),),0xc2e970:(0x700000,),0x700008:(0x500000,)})
  value=None;error=None
  try:
   if i%3==0:value=run_prels(rt,0x100000,0x200000,0x800000,stitched)
   elif i%3==1:value=per_axis(rt,0x100000,q['axis'],0x200000,q['peak'],stitched)
   else:value=ring_validation(rt,0x100000,0x200000,0xb00000,0xb00010,0x800000,0xb00020)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),source=source.hex(),value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
