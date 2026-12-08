"""Blocked-axis decisions over the same bounded signal corpus as free-axis checks."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validate_magnitude_free import cases as free_cases
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_mag_blocked_hook as ref
 rng=random.Random(20261220)
 for i,(q,_) in enumerate(free_cases()):
  if q['op']!='process_free':continue
  q['op']='process_blocked';work=bytearray.fromhex(q['work'])+bytearray(rng.randbytes(12));struct.pack_into('<I',work,4,q['axis']|(rng.randrange(2**24)<<8))
  if i%7==0:struct.pack_into('<I',work,12,0)
  if i%11==0:struct.pack_into('<I',work,16,0)
  q['work']=work.hex();data=bytearray.fromhex(q['data']);source=bytearray(0x68);cfg=bytearray(0x300);raw=bytearray(0x600);lookup=bytearray(12)
  source[0x41]=q['mode'];struct.pack_into('<Q',source,0,0x700000);struct.pack_into('<Q',data,8,0x400000);cfg[0x25c]=q['minimum_multiplier']
  for j,w in enumerate(q['windows']):
   lookup[4+j]=w['index']
   if w['index']<16:
    off=w['index']*0x30+(0x300 if q['axis']==0 else 0);raw[off:off+48]=bytes.fromhex(w['raw'])
  rt=Memory({0x100000:data,0x200000:source,0x300000:work,0x400000:cfg,0x500000:lookup,0x700000:raw})
  old_sigma=ref.sigma_pair;old_threshold=ref.threshold;ref.sigma_pair=lambda *a:q['sigma'];ref.threshold=lambda *a:q['minimum']
  try:
   try:expected=dict(ok=ref.process_blocked(rt,0x100000,0x200000,0x300000,0,0x500000,int(q['ring'])))
   except ValueError as e:expected=dict(error=str(e))
  finally:ref.sigma_pair=old_sigma;ref.threshold=old_threshold
  yield q,expected
if __name__=='__main__':harness.cases=cases;harness.main()
