"""Offline native tilt flow with bounded per-call shadow comparisons."""
import json,struct

def replacements(ask,worker,counts,path):
 import reference_pen_tilt_flow_hook as tilt
 import reference_pen_ring_distance_hook as distance
 import reference_pen_centroid_tilt_hook as centroid
 import reference_pen_ring_centroid_hook as ring
 from reference_pen_model_presence_hook import find_node
 import reference_pen_predict_dispatch_hook as predict
 original_predict=predict.run_predict_dispatch
 original_tilt=tilt.run_tilt_flow;original_distance=distance.run_ring_distance;original_centroid=centroid.run_centroid_tilt;original_ring=ring.run_ring_centroid
 stream=path.open('x')
 def base(r,obj,out=None):
  return dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),out=bytes(r.uc.mem_read(out,0x64)).hex() if out else bytes(0x64).hex())
 def geometry(r,obj):
  get=lambda p,f:r.read(p,f)[0];cfg=get(obj+0x110,'<Q');scale=get(obj+0x108,'<Q')
  return dict(ring_margin=get(cfg+0x4cc,'<I'),tip_margin=get(cfg+0x4d0,'<I'),scales=list(r.read(scale+0x58,'<2I')),epsilon=get(0x7e648,'<Q'),degrees=get(0x12a668,'<Q'))
 def models(r,obj,source,key=1):
  get=lambda p,f:r.read(p,f)[0];outer=find_node(r,get(get(obj+0x28,'<Q')+8,'<Q'),key,'<i');node=find_node(r,get(outer+0x30,'<Q'),get(source+0x2c8,'<B'),'<B') if outer else 0
  return dict(outer_present=bool(outer),vendor_present=bool(node),models=[str(get(node+0x28+a*8,'<Q')) for a in range(2)] if node else [None,None])
 def compare(q,expected):
  actual=ask(worker,q);key='tilt_'+q['op'];counts[key]+=1
  if counts[key]<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
  if actual!=expected:raise ValueError('native tilt flow state differs from reference: '+q['op'])
  if expected['ok']['error'] is not None:raise ValueError(expected['ok']['error'])
 def ring_run(r,obj,axis,peak):
  q=dict(op='ring',axis=axis,peak=peak,**base(r,obj));error=None
  try:original_ring(r,obj,axis,peak)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(**base(r,obj),error=error)))
 def centroid_run(r,obj,out,peaks,x,y):
  q=dict(op='centroid',peaks=list(r.read(peaks,'<2B')),position=[struct.unpack('<Q',struct.pack('<d',v))[0] for v in (x,y)],**base(r,obj,out),**geometry(r,obj));error=None
  try:original_centroid(r,obj,out,peaks,x,y)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(**base(r,obj,out),error=error)))
 def distance_run(r,programs,obj,source,aux,x,y):
  q=dict(op='distance',source=bytes(r.uc.mem_read(source,0x2c9)).hex(),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),scratch=[r.read(p,'<Q')[0] for p in (x,y)],**base(r,obj),**models(r,obj,source));error=None;value=None
  try:value=bool(original_distance(r,programs,obj,source,aux,x,y))
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(**base(r,obj),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),scratch=[r.read(p,'<Q')[0] for p in (x,y)],value=value,error=error)))
  return int(value)
 def tilt_run(r,programs,scratch,obj,source,aux,out,peaks,x,y):
  q=dict(op='flow',source=bytes(r.uc.mem_read(source,0x2c9)).hex(),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),scratch=list(r.read(scratch,'<2Q')),peaks=list(r.read(peaks,'<2B')),position=[struct.unpack('<Q',struct.pack('<d',v))[0] for v in (x,y)],negative_epsilon=r.read(0x12a670,'<Q')[0],enabled=bool(r.read(r.read(obj+0x110,'<Q')[0]+0x4e1,'<B')[0]),**base(r,obj,out),**geometry(r,obj),**models(r,obj,source));error=None
  try:original_tilt(r,programs,scratch,obj,source,aux,out,peaks,x,y)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(**base(r,obj,out),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),scratch=list(r.read(scratch,'<2Q')),value=None,error=error)))
 def predict_run(r,programs,obj,source,aux,rows,model,method,history):
  get=lambda p,f:r.read(p,f)[0];regions=[];lookup=[];stitched=0
  if model&0xffffffff==4:
   count=get(obj+0x240,'<I');table=get(obj+0x248,'<Q');stitched=get(obj+0x254,'<I')
   if not 1<=count<=32:raise ValueError('Unverified border region count')
   regions=[list(r.read(table+i*8+4,'<4B')) for i in range(count)]
   if stitched==1 and count>1:
    length=get(get(0xc2e258,'<Q')+2,'<H')
    if length>256:raise ValueError('Unbounded antenna lookup')
    lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  key=model&0xffffffff;key=key-2**32 if key>=2**31 else key
  q=dict(op='predict',data=bytes(r.uc.mem_read(obj,0xd70)).hex(),out=bytes(0x64).hex(),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),rows=bytes(r.uc.mem_read(rows,160)).hex(),model=model&0xffffffff,method=method&0xffffffff,history=bool(history&1),regions=regions,lookup=lookup,stitched=stitched,**models(r,obj,source,key));error=None
  try:original_predict(r,programs,obj,source,aux,rows,model,method,history)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),rows=bytes(r.uc.mem_read(rows,160)).hex(),error=error)))
 return [(original_ring,ring_run),(original_centroid,centroid_run),(original_distance,distance_run),(original_tilt,tilt_run),(original_predict,predict_run)]
