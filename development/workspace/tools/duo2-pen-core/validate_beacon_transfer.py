"""Beacon transfers, voltage/cache selection, and ordered noise gate comparisons."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_beacon_transfer_hook import run_beacon_transfer,vendor_entry,last_voltage
 from reference_pen_beacon_flow_hook import run_beacon_noise
 rng=random.Random(20261230)
 for i in range(20000):
  op=i%5
  if op<2:
   source=bytearray(rng.randbytes(0x445));out=bytearray(rng.randbytes(0x2d0 if op==0 else 0x408));vendor=rng.randrange(41);source[0x31c]=vendor;token=0x800000;db=bytearray(rng.randbytes(0x200));db[0x46]=rng.randrange(2);db[0x47]=rng.randrange(8);off=0x2c+db[0x47]*29;db[off+0x25]=rng.randrange(2);voltage=struct.unpack_from('<I',db,off+0x26)[0] if db[0x46] and db[off+0x25] else None
   rt=Memory({0x100000:source,0x200000:out,0x300000:db,0xc2e238:bytearray(struct.pack('<Q',0x300000)),0xd2ecd0:bytearray(8),0xc2d900+vendor*8:bytearray(struct.pack('<Q',token))})
   q=dict(op='black' if op==0 else 'position',source=source.hex(),out=out.hex(),vendor=token,voltage=voltage)
   run_beacon_transfer(rt,0x663544 if op==0 else 0x6635dc,0,0x200000,0x100000)
   yield q,dict(ok=dict(out=out.hex()))
  elif op==2:
   source=bytearray(rng.randbytes(0x445));out=bytearray(rng.randbytes(0x128));raw=bytearray(rng.randbytes(0x600));mode=rng.randrange(4);source[0x30a]=mode;source[0x30d]=rng.randrange(2);source[0x309]=rng.randrange(4);level=rng.randrange(3);source[0x308]=level;n=rng.choice([0,1,2,8,16,255,256]);antennas=[rng.randrange(17) for _ in range(n)];cfg=bytearray(0x300);struct.pack_into('<I',cfg,0x48,n)
   for j,a in enumerate(antennas):cfg[0x4d+j*2]=a
   thresholds=[rng.randrange(2**32) for _ in range(2)];track=bytearray(0x100);struct.pack_into('<2I',track,0xc4,*thresholds);struct.pack_into('<Q',source,0x290,0x300000)
   rt=Memory({0x100000:source,0x200000:out,0x300000:raw,0x400000:cfg,0x500000:track,0xc2e960:bytearray(struct.pack('<Q',0x600000)),0x600000:bytearray(struct.pack('<Q',0x400000-mode*0x58)),0xc2e958:bytearray(struct.pack('<Q',0x700000)),0x700000:bytearray(struct.pack('<Q',0x500000-level*8))});q=dict(op='noise',source=source.hex(),out=out.hex(),raw=raw.hex(),antennas=antennas,thresholds=thresholds);error=None
   try:run_beacon_noise(rt,0,0x200000,0x100000)
   except ValueError as e:error=str(e)
   yield q,dict(ok=dict(out=out.hex(),error=error))
  elif op==3:
   vendor=rng.randrange(256);cached=0 if i%3==0 else 0x200000;entry=bytearray(8);entry[4]=vendor if i%7==0 else rng.randrange(256);table=[rng.randrange(2**48) for _ in range(41)];cache=bytearray(struct.pack('<Q',cached));rt=Memory({0xd2ecd0:cache,0x200000:entry,0xc2d900:bytearray(struct.pack('<41Q',*table))});q=dict(op='vendor',vendor=vendor,cached=[cached,entry[4]] if cached else None,table=table);value=vendor_entry(rt,vendor);updated=not(cached and entry[4]==vendor) and vendor<=40
   yield q,dict(ok=dict(token=value,updated=updated))
  else:
   data=bytearray(rng.randbytes(0x1c+256*29+0x2a));data[0x1a]=rng.randrange(2);data[0x1b]=rng.randrange(256);data[data[0x1b]*29+0x25]=rng.randrange(2);out=bytearray(4);rt=Memory({0x100000:data,0x200000:out});q=dict(op='voltage',data=list(data));valid=last_voltage(rt,0x100000,0x200000)
   yield q,dict(ok=dict(voltage=struct.unpack('<I',out)[0] if valid else None))
if __name__=='__main__':harness.cases=cases;harness.main()
