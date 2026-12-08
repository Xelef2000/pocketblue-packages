"""Seam gates, signed power overflow, polynomial correction and opposite-axis centroid."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_seam_com_hook import run_seam_com
 rng=random.Random(20261229)
 for i in range(16000):
  data=bytearray(rng.randbytes(0xd70));source=bytearray(rng.randbytes(0x2bd));raw=bytearray(rng.randbytes(0x600));out=bytearray(rng.randbytes(0x128));axis=rng.randrange(3) if i%29==0 else rng.randrange(2);mode=rng.choice([0,1,2,3,256]);mapping=[list(rng.randrange(30) for _ in range(12)) for _ in range(2)];limits=[rng.uniform(.4,1.2) for _ in range(4)];curves=[[rng.uniform(-20,20),rng.uniform(0,1000)] for _ in range(2)];exponent=rng.uniform(-2,8);scales=[rng.uniform(.1,100) for _ in range(2)];powers=[rng.uniform(.1,2) for _ in range(2)]
  source[0x2bc]=0 if i%13==0 else 1;source[0x2b9]=1 if i%19==0 else 0;source[0x2b1:0x2b3]=bytes(rng.randrange(17) for _ in range(2));out[0x82]=rng.randrange(2);data[0xb72]=rng.randrange(2);data[0xb74:0xb76]=bytes([12,15]);struct.pack_into('<2H',data,0xb76,100,200);data[0xd4:0xd8]=bytes([0,20,0,29]);struct.pack_into('<2I',data,0xe8,rng.randrange(7),rng.randrange(7));struct.pack_into('<I',data,0x254,axis);struct.pack_into('<I',data,0xf0,mode);struct.pack_into('<Q',source,0x290,0x300000)
  for a in range(2):
   selector=source[0x2b1+a]
   if selector<16:
    off=selector*48+(0x300 if a==0 else 0);raw[off+46]=rng.choice([0,12,15,20,29,255]);
    if i%17==0:struct.pack_into('<h',raw,off+0x10,-32768);struct.pack_into('<h',raw,off+0x22,-32768)
    if i%23==0:raw[off+8:off+44]=bytes(36)
  cfg=bytearray(0x38);struct.pack_into('<4f',cfg,8,*limits);struct.pack_into('<5f',cfg,0x20,*curves[0],*curves[1],exponent);scale=bytearray(0x68);struct.pack_into('<2f',scale,0x60,*scales);profile=bytearray(0x120+mode*8);struct.pack_into('<2f',profile,0x118+mode*8,*powers)
  struct.pack_into('<Q',data,0x118,0x500000);struct.pack_into('<Q',data,0x108,0x600000);struct.pack_into('<Q',data,0x10,0x700000)
  for a in range(2):struct.pack_into('<Q',data,0x838+a*8,0x800000+a*0x100)
  q=dict(op='seam',data=data.hex(),source=source.hex(),raw=raw.hex(),out=out.hex(),mapping=mapping,limits=list(map(word,limits)),curves=[[word(v) for v in a] for a in curves],exponent=word(exponent),scales=list(map(word,scales)),power_coefficients=list(map(word,powers)))
  rt=Memory({0x100000:data,0x200000:source,0x300000:raw,0x400000:out,0x500000:cfg,0x600000:scale,0x700000:profile,0x800000:bytearray(mapping[0]),0x800100:bytearray(mapping[1])});error=None
  try:run_seam_com(rt,0x100000,0x400000,0x200000)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),out=out.hex(),error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
