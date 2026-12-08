"""Ring centroid windows and geometry-based tilt against recovered reference flow."""
import random,struct,sys,types,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def bits(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_ring_centroid_hook import run_ring_centroid
 from reference_pen_centroid_tilt_hook import run_centroid_tilt
 rng=random.Random(20261227)
 for i in range(20000):
  data=bytearray(rng.randbytes(0xd70));out=bytearray(rng.randbytes(0x64));peaks=bytearray(rng.randrange(30) for _ in range(2));position=[rng.uniform(0,30) for _ in range(2)];axis=rng.randrange(3) if i%23==0 else rng.randrange(2)
  for a in range(2):
   struct.pack_into('<b',data,0x26c+a,rng.randrange(-4,5));struct.pack_into('<9d',data,0xa10+a*0x48,*[rng.uniform(0,1000) for _ in range(9)])
  if i%31==0:data[0xa10:0xaa0]=bytes(0x90)
  data[0xd4:0xd8]=bytes([0,20,0,29]);struct.pack_into('<f',data,0x18,rng.choice([0.0,-0.1,0.01,0.1]));data[0xb6e:0xb70]=bytes(rng.randrange(2) for _ in range(2))
  rm,tm=[rng.uniform(0,3) for _ in range(2)];scales=[rng.uniform(0.1,2) for _ in range(2)];epsilon=1e-6;degrees=180/math.pi
  cfg=bytearray(0x4d4);struct.pack_into('<2f',cfg,0x4cc,rm,tm);scale=bytearray(0x60);struct.pack_into('<2f',scale,0x58,*scales);struct.pack_into('<Q',data,0x110,0x400000);struct.pack_into('<Q',data,0x108,0x500000)
  q=dict(op='ring' if i%2 else 'centroid',data=data.hex(),out=out.hex(),axis=axis,peak=peaks[0],peaks=list(peaks),position=list(map(bits,position)),ring_margin=word(rm),tip_margin=word(tm),scales=list(map(word,scales)),epsilon=bits(epsilon),degrees=bits(degrees))
  rt=Memory({0x100000:data,0x200000:out,0x300000:peaks,0x400000:cfg,0x500000:scale},{0x7e648:(epsilon,),0x12a668:(degrees,)})
  error=None
  try:
   if i%2:run_ring_centroid(rt,0x100000,axis,peaks[0])
   else:run_centroid_tilt(rt,0x100000,0x200000,0x300000,*position)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),out=out.hex(),error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
