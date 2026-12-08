"""Feedback snapshot comparisons against the bounded reference implementation."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_feedback_data_hook import run_feedback_data,feedback_instance
 from reference_pen_manager_feedback_hook import send_debug_identity,make_manager_feedback
 rng=random.Random(20261215)
 class Runtime:
  def __init__(self,regions,constants):self.regions=regions;self.constants=constants;self.uc=self;self.next=0x900000
  def alloc(self,n):p=self.next;self.next+=n+16;self.regions[p]=bytearray(n);return p
  def buf(self,p):
   for base,b in self.regions.items():
    if base<=p<base+len(b):return b,p-base
   raise ValueError('unexpected test address '+hex(p))
  def read(self,p,f):
   if p in self.constants:return self.constants[p]
   b,o=self.buf(p);return struct.unpack_from(f,b,o)
  def write(self,p,f,*v):
   if p in self.constants:self.constants[p]=v;return
   b,o=self.buf(p);struct.pack_into(f,b,o,*v)
  def mem_read(self,p,n):b,o=self.buf(p);return bytes(b[o:o+n])
  def mem_write(self,p,v):b,o=self.buf(p);b[o:o+len(v)]=v
 for i in range(30000):
  data=bytearray(rng.randbytes(0x350));payload=bytearray(rng.randbytes(32));extra=bytearray(rng.randbytes(12));manager=bytearray(rng.randbytes(0x3510));history=bytearray(rng.randbytes(0x170));source=bytearray(rng.randbytes(0x1352))
  struct.pack_into('<Q',manager,0x34f8,0x700000)
  previous=rng.randrange(2**32);identity=previous if i%3==0 else rng.randrange(2**32);initialized=bool(rng.randrange(2));mi=bool(rng.randrange(2));ci=bool(rng.randrange(2));flag=bool(rng.randrange(2));mb=list(rng.randbytes(2));kind=i%5
  data[0x348]=rng.randrange(2);data[0x25a]=rng.randrange(2);data[0x25b]=rng.randrange(2)
  c={0xc2e080:(0x200000,),0xc2e078:(0x800000,),0x800000:(int(initialized),),0xd1d620:(previous,),0xd20b40:(int(mi),),0xc2df88:(0x800001,),0x800001:(int(ci),),0xc2df90:(0x800008,),0x800008:(0x600000,),0x60a062:(int(flag),)}
  rt=Runtime({0x200000:data,0x300000:payload,0x300100:extra,0x100000:manager,0x700000:history,0x400000:source,0xd20b3c:bytearray(mb)},c)
  q=dict(data=data.hex());error=None
  if kind==0:
   q.update(op='initialize',initialized=initialized,address=0x200000);feedback_instance(rt);expected=dict(data=data.hex(),initialized=bool(c[0x800000][0]),error=None)
  elif kind==1:
   q.update(op='debug',previous=previous,identity=identity)
   try:send_debug_identity(rt,0x200000,identity)
   except ValueError as e:error=str(e)
   expected=dict(data=data.hex(),previous=c[0xd1d620][0],error=error)
  elif kind==2:
   q.update(op='store',payload=payload.hex(),extra=extra.hex(),manager_initialized=mi,configuration_initialized=ci,manager_bytes=mb,flag=flag)
   try:run_feedback_data(rt,0x2f6dc0,[0x200000,0x300000,0x300100])
   except ValueError as e:error=str(e)
   expected=dict(data=data.hex(),error=error)
  elif kind==3:
   q.update(op='eligible',manager=manager.hex(),source=rng.randrange(2**32));c[0x800000]=(1,)
   expected=bool(run_feedback_data(rt,0x360818,[0x100000,q['source'],0]))
  else:
   # Intercept only the external eligibility/storage calls, preserving reference assembly.
   import reference_pen_manager_feedback_hook as hook
   original=hook.run_feedback_data;original_debug=hook.send_debug_identity
   hook.run_feedback_data=lambda r,a,args:1
   hook.send_debug_identity=lambda *args:None
   q.update(op='payload',manager=manager.hex(),source=source.hex(),history=history.hex())
   try:make_manager_feedback(rt)(0x100000,0x400000)
   finally:hook.run_feedback_data=original;hook.send_debug_identity=original_debug
   expected=dict(manager=manager.hex(),payload=rt.regions[0x900000].hex(),extra=rt.regions[0x900030].hex())
  yield q,dict(ok=expected)
if __name__=='__main__':harness.cases=cases;harness.main()
