"""Threshold and retained compensation comparisons, including partial-error states."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_mag_compensation_hook as ref
 rng=random.Random(20261217)
 for i in range(30000):
  raw=bytearray(rng.randbytes(0x600));data=bytearray(rng.randbytes(0x5b7));source=bytearray(0x68);cfg=bytearray(0x300)
  struct.pack_into('<Q',data,8,0x400000);struct.pack_into('<Q',source,0,0x700000)
  if i%3==0:
   regions=[list(rng.randbytes(4)) for _ in range(i%5)];selected=rng.randrange(4);gain=rng.choice([0,0x3f800000,0x7fc00000,0x7f800000,0xbf800000,rng.getrandbits(32)]);base=rng.getrandbits(32);window=rng.randrange(18);axis=rng.randrange(3)
   topology=bytearray(0x48);bounds=bytearray(32);struct.pack_into('<Q',data,0,0x500000);struct.pack_into('<Q',topology,8,0x600000);struct.pack_into('<I',topology,0x20,len(regions));struct.pack_into('<I',topology,0x44,selected)
   for j,row in enumerate(regions):bounds[j*8+4:j*8+8]=bytes(row)
   struct.pack_into('<I',cfg,600,gain);struct.pack_into('<I',cfg,0x240+axis*4,base)
   rt=Memory({0x100000:data,0x200000:source,0x400000:cfg,0x500000:topology,0x600000:bounds,0x700000:raw})
   q=dict(op='threshold',raw=raw.hex(),window=window,axis=axis,regions=regions,selected=selected,gain=gain,base=base)
   try:expected=dict(ok=ref.threshold(rt,0x100000,0x200000,window,axis))
   except ValueError as e:expected=dict(error=str(e))
   yield q,expected;continue
  mode=rng.randrange(6);axis=rng.randrange(3);which=rng.randrange(3);antenna=rng.randrange(20);local=bool(rng.randrange(2));ring=rng.randrange(2);shift=rng.randrange(4);sigma=rng.randrange(65536);free=bool(rng.randrange(2));powers=[rng.getrandbits(32) for _ in range(2)];jt=rng.getrandbits(32);mult=rng.randrange(256);out=rng.getrandbits(32)
  source[0x41]=mode;jnr=bytearray(rng.randbytes(48));selections_mem=bytearray(0x400);jnr_limits=bytearray(0x200);power_mem=bytearray(0x80);flags=[bytearray(262),bytearray(262)]
  # Most cases refresh usable windows; retain negative/sentinel exits as well.
  if i%7:
   for a in range(2):jnr[a*24+8]=a;jnr[a*24+20]=a+2
  data[0xe0]=mode if i%4==0 else 9;data[0x5ac]=i%2
  keys=[(jnr[a*24+o]+shift)&255 for a in range(2) for o in (8,20)]
  tables=[[],[[k,rng.randrange(18)] for k in keys]]
  if i%9==0:tables[1]=tables[1][:2]
  for countoff,entryoff,table in [(0x48,0x4c,tables[0]),(0x50,0x54,tables[1])]:
   struct.pack_into('<I',selections_mem,mode*0x58+countoff,len(table))
   for j,row in enumerate(table):selections_mem[mode*0x58+entryoff+j*2:mode*0x58+entryoff+j*2+2]=bytes(row)
  for a in range(2):
   struct.pack_into('<2I',power_mem,a*0x40,*powers);flags[a][antenna+6]=0 if free else 1
   struct.pack_into('<I',jnr_limits,((ring^1)&1)*0x18+(4 if mode==0 else 0x14)+(0xa8 if a==1 else 0xc),jt)
   for loc in range(2):
    baseoff=a*0x30+loc*0x60
    data[baseoff+0x4c]=0;data[baseoff+0x4d]=rng.choice([8,18,255])
   for window in range(16):raw[window*0x30+(0x300 if a==0 else 0)+0x2c:window*0x30+(0x300 if a==0 else 0)+0x2e]=bytes([0,8])
  if i%17==0:
   for a in range(2):data[a*24+0xe8:a*24+0xec]=bytes(4);data[a*24+0xf4:a*24+0xf8]=bytes(4)
  for off,ptr in [(0x10,0x500000),(0x18,0x600000)]:struct.pack_into('<Q',data,off,ptr)
  for off,ptr in [(0x18,0x710000),(0x28,0x720000),(0x30,0x720200),(0x50,0x730000)]:struct.pack_into('<Q',source,off,ptr)
  cfg[0x260]=mult
  rt=Memory({0x100000:data,0x200000:source,0x300000:bytearray(struct.pack('<I',out)),0x400000:cfg,0x500000:selections_mem,0x600000:jnr_limits,0x700000:raw,0x710000:power_mem,0x720000:flags[0],0x720200:flags[1],0x730000:jnr}, {0x2a3a01+mode:(shift,),0x2a36e0+which*2:(0,1)})
  q=dict(op='compensate',data=data.hex(),out=out,mode=mode,axis=axis,antenna=antenna,which=which,local=local,shift=shift,selections=tables,jnr=jnr.hex(),raw=raw.hex(),sigma=sigma,free=free,powers=powers,jnr_threshold=jt,local_multiplier=mult)
  old=ref.run_mag_helper;ref.run_mag_helper=lambda *a:sigma
  value=None;error=None
  try:value=ref.compensation(rt,0x100000,0x200000,0x300000,axis,antenna,which,ring,int(local))
  except ValueError as e:error=str(e)
  finally:ref.run_mag_helper=old
  yield q,dict(ok=dict(data=data.hex(),out=rt.read(0x300000,'<I')[0],value=value,error=error))
if __name__=='__main__':harness.cases=cases;harness.main()
