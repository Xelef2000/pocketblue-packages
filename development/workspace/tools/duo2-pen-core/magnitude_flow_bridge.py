"""Offline native magnitude flow with per-call reference state comparison."""
import json

def query(r,obj,out,source):
 get=lambda p,f:r.read(p,f)[0]
 incoming=bytes(r.uc.mem_read(source,0x68));mode=incoming[0x41];count=incoming[0x40];windows=incoming[0x58]
 cfg=dict(lookup_present=mode in (0,1,2,4,5),indices=[[255,255] for _ in range(8)],axis_lookup=[0,1,0],sigma=[[[0,0],[0,0]],[[0,0],[0,0]]],peak_policy=[0,0],regions=[],selected_region=0,edge_gain=0x3F800000,threshold_base=[0,0],minimum_multiplier=0,radius=[0,0],power_indices=[[0,0],[0,0]],compensation_thresholds=[[0,0],[0,0]],shift=0,selections=[[],[]],local_multiplier=0)
 q=dict(op='flow',data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),out=bytes(r.uc.mem_read(out,0x34)).hex(),source=incoming.hex(),raw=bytes(0x600).hex(),jnr=bytes(64).hex(),flags=[[False]*262 for _ in range(2)],bounds=[[0,0],[0,0]],noise=[[0]*16 for _ in range(2)],powers=[[0]*16 for _ in range(2)],calibration=cfg)
 disabled=(get(source+0x5C,'<I')==1 and (mode!=0 or get(source+0x44,'<I')==2)) or incoming[0x61]
 if disabled or windows>16 or count>8 or mode>5:return q
 q['raw']=bytes(r.uc.mem_read(get(source,'<Q'),0x600)).hex()
 if mode in (0,1,2,5):q['jnr']=bytes(r.uc.mem_read(get(source+0x50,'<Q'),64)).hex()
 if not count or not cfg['lookup_present']:return q
 if mode==4:q['jnr']=bytes(r.uc.mem_read(get(source+0x50,'<Q'),64)).hex()
 private=get(obj+8,'<Q');category=incoming[0x48];lookup=private+{0:0xEC,1:0xB4,2:0xD0,4:4,5:0x68}[mode]
 cfg['indices'][:count]=[list(r.read(lookup+i*12+4,'<2B')) for i in range(count)]
 cfg['axis_lookup']=list(r.read(0x2A3A04,'<3I'));cfg['peak_policy']=list(r.read(0x2A39F5+mode*2,'<2B'))
 q['flags']=[[bool(v) for v in r.uc.mem_read(get(source+0x28+a*8,'<Q'),262)] for a in range(2)]
 q['bounds']=[list(r.read(get(source+8,'<Q')+a*2,'<2B')) for a in range(2)]
 q['noise']=[list(r.read(get(source+0x38,'<Q')+a*0x20,'<16H')) for a in range(2)]
 q['powers']=[list(r.read(get(source+0x18,'<Q')+a*0x40,'<16I')) for a in range(2)]
 cfg['sigma']=[[[get(private+category*0x30+mode*8+(0x1A0 if a else 0x104)+((0 if ring else 2)+j)*2,'<H') for j in range(2)] for a in range(2)] for ring in range(2)]
 top=get(obj,'<Q');regions=get(top+0x20,'<I')
 if regions>3:raise ValueError('unbounded magnitude threshold topology')
 cfg['regions']=[list(r.read(get(top+8,'<Q')+i*8+4,'<4B')) for i in range(regions)];cfg['selected_region']=get(top+0x44,'<I');cfg['edge_gain']=get(private+600,'<I');cfg['threshold_base']=list(r.read(private+category*8+0x240,'<2I'));cfg['minimum_multiplier']=get(private+0x25C,'<B');cfg['radius']=[get(private+0x25F,'<B'),get(private+0x25E,'<B')]
 cfg['power_indices']=[list(r.read(0x2A36E0+j*2,'<2B')) for j in range(2)]
 cfg['compensation_thresholds']=[[get(get(obj+0x18,'<Q')+category*0x30+((ring^1)&1)*0x18+(4 if mode==0 else 0x14)+(0xA8 if a else 0xC),'<I') for a in range(2)] for ring in range(2)];cfg['local_multiplier']=get(private+0x260,'<B')
 if mode<3:
  cfg['shift']=get(0x2A3A01+mode,'<B');selection=get(obj+0x10,'<Q')+mode*0x58
  for j,(countoff,entryoff) in enumerate(((0x48,0x4C),(0x50,0x54))):
   size=get(selection+countoff,'<I');cfg['selections'][j]=[list(r.read(selection+entryoff+i*2,'<2B')) for i in range(size)] if size<=255 else [[0,0]]*256
 return q

def replacements(ask,worker,counts,path):
 import reference_pen_mag_flow_hook as ref
 original=ref.make_mag_flow
 stream=path.open('x')
 def make(r):
  oracle=original(r)
  def run(obj,out,source):
   q=query(r,obj,out,source);error=None
   try:oracle(obj,out,source)
   except ValueError as e:error=str(e)
   expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),out=bytes(r.uc.mem_read(out,0x34)).hex(),error=error))
   actual=ask(worker,q);counts['magnitude_flow']+=1
   if counts['magnitude_flow']<=2000 or actual!=expected:
    stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
   if actual!=expected:raise ValueError('native magnitude flow state differs from reference')
   state=actual['ok'];r.uc.mem_write(obj,bytes.fromhex(state['data']));r.uc.mem_write(out,bytes.fromhex(state['out']))
   if state['error'] is not None:raise ValueError(state['error'])
  return run
 return [(original,make)]
