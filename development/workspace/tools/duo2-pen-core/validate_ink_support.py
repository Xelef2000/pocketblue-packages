"""Physical border, stitched crop and ring-centroid flow state comparisons."""
import random,struct,sys,types,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def bits(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_border_com_hook import run_border_com
 from reference_pen_stitched_crop_hook import run_stitched_crop
 from reference_pen_ring_centroids_flow_hook import run_ring_centroids_flow
 rng=random.Random(20261228)
 for i in range(24000):
  data=bytearray(rng.randbytes(0xd70));source=bytearray(rng.randbytes(0x2bd));raw=bytearray(rng.randbytes(0x600));table=bytearray(64);mapping=[list(rng.randrange(7) for _ in range(12)) for _ in range(2)];bounds=[[0,20],[0,29]];axis=rng.randrange(3) if i%19==0 else rng.randrange(2)
  data[0xd4:0xd8]=bytes([0,20,0,29]);data[0xb74:0xb76]=bytes([12,15]);struct.pack_into('<I',data,0x254,axis);struct.pack_into('<I',data,8,rng.randrange(5));struct.pack_into('<f',data,0x100,rng.uniform(0,3));struct.pack_into('<Q',data,0x248,0x400000);source[0x2bc]=rng.randrange(2);source[0x2b9]=rng.randrange(2);source[0x2b0]=rng.randrange(6)
  for a,pair in enumerate(bounds):struct.pack_into('<2B',table,4+a*2,*pair)
  if i%3==0:
   peak=rng.choice([0,12,15,20,29,255,5]);other=rng.randrange(256);coeff=[[rng.uniform(-1,1),rng.uniform(-1,1)] for _ in range(6)];threshold=[rng.uniform(0,2e5) for _ in range(2)];cfg=bytearray(0x14);struct.pack_into('<2f',cfg,0xc,*threshold);struct.pack_into('<Q',data,0x10,0x500000)
   constants={0x25ec58:(0.6,),0x280f70:(-0.6,),0x5df30:(-0.6,),0x5df38:(0.6,)};regions={0x100000:data,0x200000:source,0x400000:table,0x500000:cfg}
   for a in range(2):struct.pack_into('<Q',data,0x838+a*8,0x600000+a*0x100);regions[0x600000+a*0x100]=bytearray(mapping[a])
   for j,pair in enumerate(coeff):
    constants[0x100000+(0x908 if source[0x2b9] else 0x848+struct.unpack_from('<I',data,8)[0]*48)+j*8]=(0x700000+j*16,);regions[0x700000+j*16]=bytearray(struct.pack('<2f',*pair))
   if i%21==0:struct.pack_into('<3I',data,0x174,0,0,0)
   q=dict(op='border',data=data.hex(),source=source.hex(),bounds=bounds,mapping=mapping,coefficients=[[word(v) for v in a] for a in coeff],thresholds=list(map(word,threshold)),limit=bits(.6),high_negative=bits(-.6),low_clip=[bits(-.6),bits(.6)],peak=peak,other=other,axis=axis)
   rt=Memory(regions,constants);value=None;error=None
   try:value=bits(run_border_com(rt,0x100000,0x200000,peak,other,axis))
   except ValueError as e:error=str(e)
   yield q,dict(ok=dict(data=data.hex(),value=value,error=error))
  elif i%3==1:
   regions=[[0,29],[30,59]];lookup=[rng.choice([0,1,2,255]) for _ in range(60)];bounds=[[0,20],[0,29]];struct.pack_into('<2B',table,14,*regions[1]);struct.pack_into('<I',data,0x240,2);peaks=bytearray(rng.randrange(70) for _ in range(2));roi=[[0,100],[0,100]];transmitter=rng.randrange(3);source[0x2b1:0x2b5]=bytes(rng.randrange(17) for _ in range(4));struct.pack_into('<Q',source,0x290,0x300000);struct.pack_into('<Q',source,0x298,0x800000)
   for j in range(32):
    start=rng.randrange(-5,70);struct.pack_into('<2b',raw,j*48+44,start,start+rng.randrange(12))
   q=dict(op='crop',data=data.hex(),source=source.hex(),raw=raw.hex(),axis=axis,roi=roi,regions=regions,bounds=bounds,lookup=lookup,peaks=list(peaks),transmitter=transmitter)
   rt=Memory({0x100000:data,0x200000:source,0x300000:raw,0x400000:table,0x500000:bytearray(lookup),0x600000:peaks,0x800000:bytearray([0,100,0,100])},{0xc2e258:(0x900000,),0x900002:(len(lookup),),0xc2e970:(0xa00000,),0xa00008:(0x500000,)})
   error=None
   try:run_stitched_crop(rt,0x100000,0x200000,0x600000,transmitter)
   except ValueError as e:error=str(e)
   yield q,dict(ok=dict(data=data.hex(),value=None,error=error))
  else:
   storage=bool(rng.randrange(2));aux=bytearray(rng.randbytes(0x300));powers=[[rng.randrange(2**32) for _ in range(9)] for _ in range(2)];cleaned=[[rng.randrange(2**32) for _ in range(9)] for _ in range(2)];tip=[rng.randrange(-5,40) for _ in range(2)];ring=[rng.randrange(-5,40) for _ in range(2)];near=bool(rng.randrange(2));border=bool(rng.randrange(2))
   for a in range(2):struct.pack_into('<9d',data,0xa10+a*72,*[rng.uniform(0,1000) for _ in range(9)]);struct.pack_into('<9d',data,0xaa0+a*72,*[rng.uniform(0,1000) for _ in range(9)])
   if storage:primary,alternate,out,td,pd,peaks,shifts=0x100a10,0x100aa0,0x1009e0,0x10026e,0x10026a,0x100268,0x10026c
   else:primary,alternate,out,td,pd,peaks,shifts=0x300000,0x300090,0x300120,0x300130,0x300132,0x300134,0x300136
   rt=Memory({0x100000:data,0x300000:aux,0x400000:bytearray(struct.pack('<18I',*sum(powers,[]))),0x500000:bytearray(struct.pack('<18I',*sum(cleaned,[]))),0x600000:bytearray(struct.pack('<2b2b',*tip,*ring))})
   rt.write(out,'<2d',-1.,-1.);rt.write(td,'<2B',0,0);rt.write(pd,'<2B',0,0);rt.write(peaks,'<2B',0,0);rt.write(shifts,'<2b',0,0)
   q=dict(op='ring',data=data.hex(),powers=powers,cleaned=cleaned,tip_centers=tip,ring_centers=ring,near=near,border=border,object_storage=storage,out=list(rt.read(out,'<2Q')),tip_delta=list(rt.read(td,'<2B')),peak_delta=list(rt.read(pd,'<2B')),peaks=list(rt.read(peaks,'<2B')),shifts=list(rt.read(shifts,'<2b')))
   run_ring_centroids_flow(rt,0x100000,primary,0x400000,alternate,0x500000,out,td,pd,peaks,shifts,0x600000,0x600002,int(near),int(border))
   yield q,dict(ok=dict(data=data.hex(),primary=[list(rt.read(primary+a*72,'<9Q')) for a in range(2)],alternate=[list(rt.read(alternate+a*72,'<9Q')) for a in range(2)],out=list(rt.read(out,'<2Q')),tip_delta=list(rt.read(td,'<2B')),peak_delta=list(rt.read(pd,'<2B')),peaks=list(rt.read(peaks,'<2B')),shifts=list(rt.read(shifts,'<2b'))))
if __name__=='__main__':harness.cases=cases;harness.main()
