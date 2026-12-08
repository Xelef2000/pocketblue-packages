"""Compare free-axis search and decisions, including inclusive boundary-bin reads."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_mag_free_hook as ref
 rng=random.Random(20261219)
 for i in range(40000):
  data=bytearray(rng.randbytes(0x5b7));source=bytearray(0x68);work=bytearray(rng.randbytes(12));state=rng.getrandbits(32);raw=bytearray(rng.randbytes(0x600));cfg=bytearray(0x300);lookup=bytearray(12);flags=[bytearray(rng.randrange(2) for _ in range(512)) for _ in range(2)];bounds=[[0,30],[0,30]];sigma=[[rng.randrange(65536) for _ in range(2)] for _ in range(2)];axis=rng.randrange(3);mode=rng.randrange(6);minimum=rng.getrandbits(32);multiplier=rng.randrange(256);radius=rng.randrange(12);primary=bool(rng.randrange(2));ring=bool(rng.randrange(2));retain=bool(rng.randrange(2))
  indices=[rng.choice([255,16,rng.randrange(16)]) if i%11==0 else rng.randrange(16) for _ in range(2)];lookup[4:6]=bytes(indices)
  struct.pack_into('<Q',data,8,0x400000);struct.pack_into('<I',data,0x5a4,rng.randrange(4));data[0x5ad]=i%3==0
  for o,p in [(0,0x700000),(8,0x800000),(0x28,0x810080),(0x30,0x810280)]:struct.pack_into('<Q',source,o,p)
  source[0x41]=mode;cfg[0x25c]=multiplier;cfg[0x25e]=radius;cfg[0x25f]=radius
  for a in range(2):
   for w in range(16):raw[w*0x30+(0x300 if a==0 else 0)+44]=rng.choice([0,8,20,250])
  windows=[]
  for a in range(2):
   axis_windows=[]
   for index in indices:
    if index>=16:axis_windows.append(dict(index=index,raw=bytes(48).hex(),powers=[0]*10,blocked=[False]*10));continue
    off=index*0x30+(0x300 if a==0 else 0);row=raw[off:off+48];start=row[44] if row[44]<128 else row[44]-256
    axis_windows.append(dict(index=index,raw=row.hex(),powers=list(struct.unpack_from('<10I',data,index*0x48+(0x124 if a==0 else 0x148))),blocked=[bool(flags[a][128+start+j+6]) for j in range(10)]))
   windows.append(axis_windows)
  if i%2:
   work[9]=rng.randrange(4);chosen=min(work[9],1);row=windows[min(axis,1)][chosen]
   work[0]=(bytes.fromhex(row['raw'])[44]+rng.randrange(11))&255;work[8]=indices[chosen]
  rt=Memory({0x100000:data,0x200000:source,0x300000:work,0x300100:bytearray(struct.pack('<I',state)),0x400000:cfg,0x500000:lookup,0x700000:raw,0x800000:bytearray(sum(bounds,[])),0x810000:flags[0],0x810200:flags[1]})
  old_helper=ref.run_mag_helper;old_threshold=ref.threshold
  ref.run_mag_helper=lambda r,addr,args:sigma[args[4]][args[3]]
  ref.threshold=lambda *args:minimum
  try:
   if i%2==0:
    q=dict(op='search_free',data=data.hex(),work=work.hex(),state=state,axis=axis,windows=windows,sigma=sigma,bounds=bounds);value=None;error=None
    try:value=ref.search_free(rt,0x100000,0x200000,0x300000,0,0x300100,0x500000,axis,int(ring))
    except ValueError as e:error=str(e)
    expected=dict(ok=dict(work=work.hex(),state=rt.read(0x300100,'<I')[0],value=value,error=error))
   else:
    q=dict(op='process_free',data=data.hex(),work=work.hex(),axis=axis,windows=windows[min(axis,1)],sigma=sigma[min(axis,1)],primary=primary,ring=ring,retain=retain,mode=mode,minimum=minimum,minimum_multiplier=multiplier,radius=radius)
    try:expected=dict(ok=ref.process_free(rt,0x100000,0x200000,0x300000,0,0x500000,axis,int(primary),int(ring),int(retain)))
    except ValueError as e:expected=dict(error=str(e))
  finally:ref.run_mag_helper=old_helper;ref.threshold=old_threshold
  yield q,expected
if __name__=='__main__':harness.cases=cases;harness.main()
