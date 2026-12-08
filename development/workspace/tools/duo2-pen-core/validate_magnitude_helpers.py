"""Magnitude helper transitions, integer overflow and axis-specific noise comparisons."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_mag_helpers_hook import run_mag_helper,slice_offset
 rng=random.Random(20261218)
 for i in range(40000):
  kind=i%4
  if kind==0:
   bit=rng.randrange(256);mode=rng.randrange(8);rt=Memory({0x300000:bytearray(2)})
   q=dict(op='attributes',bit=bit,mode=mode)
   try:run_mag_helper(rt,0x68e92c,[0,bit,mode,0x300000,0x300001]);expected=dict(ok=[bool(v) for v in rt.regions[0x300000]])
   except ValueError as e:expected=dict(error=str(e))
  elif kind==1:
   raw=bytearray(rng.randbytes(48));powers=[rng.getrandbits(32) for _ in range(9)];real,imag,maximum=[rng.getrandbits(32) for _ in range(3)];antenna=rng.randrange(256);which=rng.randrange(3);index=rng.randrange(11)
   result=bytearray(struct.pack('<3IB',real,imag,maximum,antenna));rt=Memory({0x300000:result,0x400000:raw,0x500000:bytearray(struct.pack('<9I',*powers)),0x600000:bytearray(struct.pack('<4Q',0x400000,0x500000,0x400000,0x500000))})
   q=dict(op='accumulate',raw=raw.hex(),powers=powers,real=real,imag=imag,maximum=maximum,antenna=antenna,which=which,index=index);error=None
   try:run_mag_helper(rt,0x690b08,[0,0x300000,0x300004,0x300008,0x30000c,0x600000,which,index])
   except ValueError as e:error=str(e)
   real,imag,maximum,antenna=struct.unpack('<3IB',result);expected=dict(ok=dict(real=real,imag=imag,maximum=maximum,antenna=antenna,error=error))
  else:
   data=bytearray(rng.randbytes(0x5b7));source=bytearray(0x68);cfg=bytearray(0x300);lookup=bytearray(12);raw=bytearray(0x600);noise_mem=bytearray(0x80);flags=[bytearray(16),bytearray(16)];mode=rng.randrange(6);ring=rng.randrange(2)
   source[0x41]=mode;lookup[4:6]=bytes([0,1]);struct.pack_into('<Q',data,8,0x400000)
   for off,p in [(0,0x700000),(0x28,0x720000),(0x30,0x720100),(0x38,0x710000)]:struct.pack_into('<Q',source,off,p)
   sigma=[[rng.randrange(65536) for _ in range(2)] for _ in range(2)];noise=[[rng.randrange(65536) for _ in range(2)] for _ in range(2)];free=[bool(rng.randrange(2)) for _ in range(2)];powers=[]
   for axis in range(2):
    for j in range(2):
     struct.pack_into('<H',cfg,mode*8+(0x1a0 if axis else 0x104)+((0 if ring else 2)+j)*2,sigma[axis][j]);struct.pack_into('<H',noise_mem,axis*0x20+(j+slice_offset(mode))*2,noise[axis][j])
    flags[axis][10]=0 if free[axis] else 1
    powers.append([struct.unpack_from('<I',data,j*0x48+(0x158 if axis else 0x134))[0] for j in range(2)])
   rt=Memory({0x100000:data,0x200000:source,0x300000:lookup,0x400000:cfg,0x700000:raw,0x710000:noise_mem,0x720000:flags[0],0x720100:flags[1]})
   q=dict(op='noise' if kind==2 else 'local',data=data.hex(),sigma=sigma,noise=noise,free=free,powers=powers)
   run_mag_helper(rt,0x68ea4c if kind==2 else 0x68eba8,[0x100000,0x200000,0,0x300000,ring]);expected=dict(ok=dict(data=data.hex()))
  yield q,expected
if __name__=='__main__':harness.cases=cases;harness.main()
