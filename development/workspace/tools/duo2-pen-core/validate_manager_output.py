"""Compare complete bounded report batches, including rejected counts and preserved bytes."""
import json, math, random, struct, sys, types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_output_hook import update_reporter
 rng=random.Random(20261214)
 class Runtime:
  def __init__(self,m,c):self.m=m;self.c=c;self.uc=self
  def read(self,p,f):
   if p in self.c:return self.c[p]
   return struct.unpack_from(f,self.m,p-0x100000)
  def write(self,p,f,*v):
   if 0x100000<=p<0x103510:struct.pack_into(f,self.m,p-0x100000,*v)
   else:self.c[p]=v
  def mem_read(self,p,n):
   if p==0x700030:return struct.pack('<I',self.c[p][0])
   return bytes(self.m[p-0x100000:p-0x100000+n])
  def mem_write(self,p,v):self.m[p-0x100000:p-0x100000+len(v)]=v
 for i in range(10000):
  m=bytearray(rng.randbytes(0x3510));m[0x47f]=i%12
  prev=rng.randrange(2**32);axis=rng.randrange(3);flip=[rng.randrange(2) for _ in range(2)];swap=rng.randrange(2);dims=list(struct.unpack_from('<2I',m,0x150));identity=rng.randrange(2**32)
  enabled=bool(rng.randrange(2));gap,width,left=[rng.randrange(2**32) for _ in range(3)];fold=rng.randrange(256);relative=bool(rng.randrange(2))
  for off,p in [(0x1c0,0x800000),(0x1c8,0x800001),(0x1d0,0x800002),(0x34f8,0x700000)]:struct.pack_into('<Q',m,off,p)
  for j in range(9):
   if (i+j)%5==0:struct.pack_into('<H',m,0x35c+j*20+14,65535)
  q=dict(op='update',manager=m.hex(),previous=prev,pi=struct.unpack('<Q',struct.pack('<d',math.pi))[0],axis_order=axis,flip=flip,swap=swap,dimensions=dims,identity=identity,enabled=enabled,gap=gap,width=width,left=left,fold=fold,relative=relative)
  c={0xd2a140:(prev,),0xa0eb0:(math.pi,),0xc2df90:(0x400000,),0xc2df88:(0x400010,),0x400010:(1,),0x400000:(0x500000,),0x500038:(3 if enabled else 2,),0x500048:(axis,),0xc2dfd0:(0x600000,),0xc2dfc8:(0x400011,),0x400011:(1,),0x600030:(gap,),0x500068:(width,),0x600004:(left,),0x500863:(int(relative),),0x600020:(fold,),0x800000:(flip[0],),0x800001:(flip[1],),0x800002:(swap,),0x700030:(identity,)}
  rt=Runtime(m,c);error=None
  try:update_reporter(rt,0x100000)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(manager=m.hex(),previous=c[0xd2a140][0],error=error))

if __name__=='__main__':
 harness.cases=cases
 harness.main()
