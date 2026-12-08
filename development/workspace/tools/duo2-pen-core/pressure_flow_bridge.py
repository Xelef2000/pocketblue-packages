"""Whole-pressure differential adapter; calibration remains explicit input data."""
import struct

def replacement(compare,analog_record):
 import reference_pen_pressure_flow_hook as ref
 from reference_pen_pressure_curve_hook import coefficients
 from pen_antenna_region import region_index
 original=ref.make_pressure_flow
 def make(r):
  allocations=[];allocate=r.alloc
  def alloc(n):
   address=allocate(n);allocations.append((n,address));return address
  r.alloc=alloc
  try:oracle=original(r)
  finally:r.alloc=allocate
  if [n for n,_ in allocations]!=[0x1000,40,0x560,0x530]:raise ValueError('unexpected whole pressure scratch allocation layout')
  analog_scratch=allocations[-2][1];scratch=allocations[-1][1]
  inverse=[[struct.unpack('<I',struct.pack('<f',v))[0] for v in row] for row in coefficients(r)]
  def run(obj,source,out,digital):
   get=lambda p,f:r.read(p,f)[0];before=analog_record['count'];axis=get(get(obj+8,'<Q')+0x44,'<I');counts=r.read(get(0xc2e258,'<Q'),'<2H');pointers=r.read(get(0xc2e970,'<Q'),'<2Q')
   if max(counts)>256:raise ValueError('unbounded pressure topology')
   regions=[list(r.uc.mem_read(p,n)) if n else [] for p,n in zip(pointers,counts)];region=region_index(axis,get(source+0x12e0+axis,'<B'),counts,regions)
   cfg=get(obj+0x1448,'<Q');q=dict(op='pressure_flow',data=bytes(r.uc.mem_read(obj,0x169a)).hex(),source=bytes(r.uc.mem_read(source,0x1348)).hex(),out=bytes(r.uc.mem_read(out,0x180)).hex(),digital=bytes(r.uc.mem_read(digital,0x34)).hex(),scratch=bytes(r.uc.mem_read(scratch,0x530)).hex(),analog_scratch=bytes(r.uc.mem_read(analog_scratch,0x560)).hex(),inverse=inverse,region=region,source_token=source,squared_threshold=get(cfg,'<I'),antennas=list(r.read(cfg+4,'<2B')),table=[[get(get(0xc2e968,'<Q')+i+offset,'<B') for offset in (0,10,20,110)]+list(r.read(get(0xc2e968,'<Q')+30+i*8,'<4h')) for i in range(10)])
   error=None
   try:oracle(obj,source,out,digital)
   except ValueError as e:error=str(e)
   delta=analog_record['count']-before
   if delta not in (0,1):raise ValueError('unexpected analog call count')
   q['position_alias']=get(obj+0x1408,'<Q')-obj if obj<=get(obj+0x1408,'<Q')<obj+0x169a else None
   q['analog_query']=analog_record['query'] if delta else None
   expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,0x169a)).hex(),out=bytes(r.uc.mem_read(out,0x180)).hex(),scratch=bytes(r.uc.mem_read(scratch,0x530)).hex(),analog_scratch=bytes(r.uc.mem_read(analog_scratch,0x560)).hex(),position=analog_record['expected']['ok']['position'] if delta else None,error=error))
   compare(q,expected,'pressure_flow')
  return run
 return [(original,make)]
