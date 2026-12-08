"""Offline native beacon/analog coordinators using captured native position calibration."""
def replacements(compare,position_record,include_beacon,include_analog):
 import reference_pen_beacon_flow_hook as beacon
 import reference_pen_analog_pressure_hook as analog
 result=[]
 def factory(original,kind,size):
  def make(r):
   allocations=[];allocate=r.alloc
   def alloc(n):
    p=allocate(n);allocations.append((n,p));return p
   r.alloc=alloc
   try:oracle=original(r)
   finally:r.alloc=allocate
   if [n for n,_ in allocations]!=[0x1000,40,size]:raise ValueError('unexpected outer flow scratch allocation layout')
   scratch=allocations[-1][1]
   def run(obj,out,source):
    get=lambda p,f:r.read(p,f)[0];before=position_record['count'];raw=get(source+0x290,'<Q');source_size=0x445 if kind=='beacon' else 0x460;data_size=0x30 if kind=='beacon' else 0x48;outsize=0x128 if kind=='beacon' else 0xc8
    q=dict(op=kind,outer_data=bytes(r.uc.mem_read(obj,data_size)).hex(),outer_source=bytes(r.uc.mem_read(source,source_size)).hex(),outer_out=bytes(r.uc.mem_read(out,outsize)).hex(),outer_scratch=bytes(r.uc.mem_read(scratch,size)).hex(),outer_raw=bytes(r.uc.mem_read(raw,0x600)).hex())
    if kind=='beacon':
     roi=list(r.read(get(source+0x298,'<Q'),'<4B'));peaks=list(r.read(get(source+0x2b0,'<Q'),'<2B'));pointers=r.read(get(source+0x2a8,'<Q'),'<2Q');lengths=[max(roi[a*2:a*2+2]+[peaks[a]])+1 for a in range(2)];mode=get(source+0x30a,'<B');cfg=get(get(0xc2e960,'<Q'),'<Q')+mode*0x58;count=get(cfg+0x48,'<I')
     if count>256:raise ValueError('unbounded noise configuration in adapter')
     q.update(black_config=bytes(r.uc.mem_read(get(obj+8,'<Q'),0x200)).hex(),roi=roi,thresholds=list(r.read(get(source+0x2a0,'<Q'),'<2I')),signals=[list(r.read(p,'<'+str(n)+'I')) for p,n in zip(pointers,lengths)],peaks=peaks,second=list(r.read(get(source+0x2b8,'<Q'),'<2B')),powers=[get(get(source+0x2d8,'<Q')+a*8,'<I') for a in range(2)],noise_antennas=[get(cfg+0x4d+i*2,'<B') for i in range(count)],noise_thresholds=list(r.read(get(get(0xc2e958,'<Q'),'<Q')+get(source+0x308,'<B')*8+0xc4,'<2I')))
    else:
     q.update(antennas=list(r.read(get(obj+0x40,'<Q')+4,'<2B')),table=[[get(get(0xc2e968,'<Q')+i+offset,'<B') for offset in (0,10,20,110)]+list(r.read(get(0xc2e968,'<Q')+30+i*8,'<4h')) for i in range(10)])
    error=None
    try:oracle(obj,out,source)
    except ValueError as e:error=str(e)
    delta=position_record['count']-before
    if delta not in (0,1):raise ValueError('unexpected number of position calls in outer flow')
    q['position_query']=position_record['query'] if delta else None
    posin=scratch+(0x2e0 if kind=='beacon' else 0)
    q['vendor']=get(posin+0x400,'<Q');q['voltage']=get(posin+0x3f4,'<I')
    expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,data_size)).hex(),out=bytes(r.uc.mem_read(out,outsize)).hex(),scratch=bytes(r.uc.mem_read(scratch,size)).hex(),position=position_record['expected'] if delta else None,error=error))
    compare(q,expected,kind+'_flow')
   return run
  return make
 if include_beacon:result.append((beacon.make_beacon_flow,factory(beacon.make_beacon_flow,'beacon',0x850)))
 if include_analog:result.append((analog.make_analog_pressure,factory(analog.make_analog_pressure,'analog',0x560)))
 return result
