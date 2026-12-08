"""Blocked search sequencing with explicit compensation provider responses."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_mag_blocked_hook as ref
 from reference_pen_mag_helpers_hook import slice_offset
 rng=random.Random(20261221)
 for i in range(20000):
  data=bytearray(rng.randbytes(0x5b7));source=bytearray(0x68);work=bytearray(rng.randbytes(24));state=rng.getrandbits(32);scratch=rng.getrandbits(32);mode=rng.randrange(6);indices=rng.sample(range(16),2);masks=[rng.getrandbits(32) for _ in range(2)];noise_enabled=bool(rng.randrange(2));sigma=[[rng.randrange(65536) for _ in range(2)] for _ in range(2)];powers=[[rng.getrandbits(32) for _ in range(2)] for _ in range(2)];noise=[[rng.randrange(65536) for _ in range(2)] for _ in range(2)];starts=[[rng.randrange(256) for _ in range(2)] for _ in range(2)];peaks=[[rng.randrange(256) for _ in range(2)] for _ in range(2)]
  if i%11==0:indices[rng.randrange(2)]=rng.choice([16,255])
  struct.pack_into('<I',data,0x5a4,rng.randrange(4));source[0x41]=mode;lookup=bytearray(12);lookup[4:6]=bytes(indices);raw=bytearray(0x600);power_mem=bytearray(0x80);noise_mem=bytearray(0x40);jnr=bytearray(0x3c);struct.pack_into('<2I',jnr,0x34,*masks)
  for off,p in [(0,0x700000),(0x18,0x710000),(0x38,0x720000),(0x50,0x730000)]:struct.pack_into('<Q',source,off,p)
  for a in range(2):
   for j,index in enumerate(indices):
    shifted=(index+slice_offset(mode))&255
    if index<16:
     pos=index*0x30+(0x300 if a==0 else 0);raw[pos+44]=starts[a][j];raw[pos+46]=peaks[a][j]
    if shifted<16:struct.pack_into('<I',power_mem,a*0x40+shifted*4,powers[a][j]);struct.pack_into('<H',noise_mem,a*0x20+shifted*2,noise[a][j])
  rt=Memory({0x100000:data,0x200000:source,0x300000:work,0x300100:bytearray(struct.pack('<I',state)),0x300200:bytearray(struct.pack('<I',scratch)),0x500000:lookup,0x700000:raw,0x710000:power_mem,0x720000:noise_mem,0x730000:jnr})
  events=[];q=dict(op='search_blocked',data=data.hex(),work=work.hex(),state=state,scratch=scratch,mode=mode,indices=indices,masks=masks,noise_enabled=noise_enabled,sigma=sigma,powers=powers,noise=noise,starts=starts,peaks=peaks,events=events)
  responses=[(rng.choice([0,2**32-1,rng.getrandbits(32)]),rng.randrange(11)) for _ in range(8)];failure=rng.randrange(8) if i%17==0 else None
  old_sigma=ref.sigma_pair;old_comp=ref.compensation;ref.sigma_pair=lambda r,o,s,a,ring:sigma[a]
  def compensate(r,obj,src,out,axis,antenna,which,ring,local):
   n=len(events);incoming=r.read(out,'<I')[0];value,code=responses[n];r.write(out,'<I',value);data[0xe0]=code;error='synthetic compensation failure' if n==failure else None
   events.append(dict(request=dict(axis=axis,antenna=antenna,which=which,local=bool(local)),input=incoming,data=data.hex(),out=value,code=code,error=error))
   if error:raise ValueError(error)
   return code
  ref.compensation=compensate;value=None;error=None
  try:
   try:value=ref.search_blocked(rt,0x300200,0x100000,0x200000,0x300000,0,0x300100,0x500000,int(noise_enabled),1)
   except ValueError as e:error=str(e)
  finally:ref.sigma_pair=old_sigma;ref.compensation=old_comp
  yield q,dict(ok=dict(data=data.hex(),work=work.hex(),state=rt.read(0x300100,'<I')[0],scratch=rt.read(0x300200,'<I')[0],value=value,error=error,events_used=len(events)))
if __name__=='__main__':harness.cases=cases;harness.main()
