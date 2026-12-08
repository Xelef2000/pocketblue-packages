"""Offline native edge-feature flow, validated against per-call oracle state."""
import json

def replacements(ask,worker,counts,path,include_ink=False,include_position=False,include_beacon=False,include_analog=False,include_pressure=False):
 import reference_pen_edge_feature_flow_hook as ref
 import reference_pen_feature_flow_hook as whole_ref
 import reference_pen_xgboost_flow_hook as xgb_ref
 from reference_pen_model_presence_hook import find_node
 import reference_pen_ink_flow_hook as ink_ref
 original_ink=ink_ref.run_ink_flow
 original_xgb=xgb_ref.run_xgboost_flow
 original_whole=whole_ref.run_feature_flow
 original=ref.run_edge_feature_flow;stream=path.open('x')
 def query(r,obj,source,aux):
  get=lambda p,f:r.read(p,f)[0]
  count=get(obj+0x240,'<I');table=get(obj+0x248,'<Q');stitched=get(obj+0x254,'<I')==1;lookup=[]
  if not 1<=count<=32:raise ValueError('Unbounded edge feature topology')
  if stitched and count>1:
   length=get(get(0xc2e258,'<Q')+2,'<H')
   if length>256:raise ValueError('Unbounded edge feature lookup')
   lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  vendor=get(obj+8,'<I');special=get(source+0x2b9,'<B');offset=0x908 if special else 0x848+min(vendor,3)*48
  coefficients=[];present=[];slots=[]
  for i in range(6):
   pointer=get(obj+offset+i*8,'<Q');present.append(bool(pointer));coefficients.append(list(r.read(pointer,'<2I')) if pointer else [0,0])
  for a in range(2):
   pointer=get(obj+0x838+a*8,'<Q');slots.append(list(r.uc.mem_read(pointer,10)) if pointer else [255]*10)
  level=get(source+0x2b7,'<B');gain=get(get(0xc2e238,'<Q')+0x148+level*8,'<I') if level<=2 else 0x3f800000
  q=dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),source=bytes(r.uc.mem_read(source,0x3f8)).hex(),raw=bytes(r.uc.mem_read(get(source+0x290,'<Q'),0x600)).hex(),aux=bytes(r.uc.mem_read(aux,0xf00)).hex(),bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)],regions=[list(r.read(table+i*8+6,'<2B')) for i in range(count)],lookup=lookup,stitched=stitched,voltage_reference=get(get(obj+0x10,'<Q')+0x128,'<I'),gain=gain,ratio_indices=list(r.read(0x2a399a,'<2B')),shape_indices=list(r.read(0x2a399c,'<2B')),angle_scale=get(0x280f68,'<Q'),coefficients=coefficients,coefficient_present=present,coefficient_slots=slots)
  return q
 position_record={'count':0}
 analog_record={'count':0}
 def compare(q,expected,kind):
  if kind=='analog_flow':analog_record.update(count=analog_record['count']+1,query=q,expected=expected)
  if kind=='position_flow':position_record.update(count=position_record['count']+1,query=q,expected=expected)
  actual=ask(worker,q);counts[kind]+=1
  if counts[kind]<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
  if actual!=expected:raise ValueError('native feature state differs from reference: '+kind)
  if expected['ok']['error'] is not None:raise ValueError(expected['ok']['error'])
 def run(r,obj,source,aux):
  q=query(r,obj,source,aux);error=None
  try:original(r,obj,source,aux)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(aux=bytes(r.uc.mem_read(aux,0xf00)).hex(),error=error)),'feature_flow_edge')
 def whole(r,obj,source,aux,distance,area,near,border,history):
  q=query(r,obj,source,aux);q.update(op='flow',distance=list(r.read(distance,'<2Q')),area=area,near=bool(near&1),border=bool(border&1),history=bool(history&1),scales=list(r.read(r.read(obj+0x108,'<Q')[0]+0x58,'<2I')),invalid_methods=list(r.read(0x5fbd0,'<4I')));error=None
  try:original_whole(r,obj,source,aux,distance,area,near,border,history)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(aux=bytes(r.uc.mem_read(aux,0xf00)).hex(),error=error)),'feature_flow_whole')
 def xgboost(r,programs,scratch,obj,source,aux,rows,near,border):
  get=lambda p,f:r.read(p,f)[0];q=query(r,obj,source,aux);table=get(obj+0x248,'<Q');root=get(get(obj+0x28,'<Q')+8,'<Q');outer_present=[];vendor_present=[];models=[]
  for model in range(5):
   outer=find_node(r,root,model,'<i');node=find_node(r,get(outer+0x30,'<Q'),get(source+0x2c8,'<B'),'<B') if outer else 0
   outer_present.append(bool(outer));vendor_present.append(bool(node));models.append([str(get(node+0x28+a*8,'<Q')) for a in range(2)] if node else [None,None])
  q.update(op='xgboost',row_alias=rows-aux if aux<=rows<aux+0xf00 else None,regions_full=[list(r.read(table+i*8+4,'<4B')) for i in range(get(obj+0x240,'<I'))],outer_present=outer_present,vendor_present=vendor_present,models=models,rows=bytes(r.uc.mem_read(rows,160)).hex(),scratch=list(r.read(scratch,'<2Q')),near=bool(near&1),border=bool(border&1),scales=list(r.read(get(obj+0x108,'<Q')+0x58,'<2I')),invalid_methods=list(r.read(0x5fbd0,'<4I')));error=None
  try:original_xgb(r,programs,scratch,obj,source,aux,rows,near,border)
  except ValueError as e:error=str(e)
  compare(q,dict(ok=dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),aux=bytes(r.uc.mem_read(aux,0xf00)).hex(),rows=bytes(r.uc.mem_read(rows,160)).hex(),scratch=list(r.read(scratch,'<2Q')),error=error)),'feature_flow_xgboost')
 def ink_query(r,scratch,obj,source,xptr,yptr,out,raw,ringx,ringy):
  get=lambda p,f:r.read(p,f)[0];q=query(r,obj,source,scratch);table=get(obj+0x248,'<Q');root=get(get(obj+0x28,'<Q')+8,'<Q');outer_present=[];vendor_present=[];models=[]
  for model in range(5):
   outer=find_node(r,root,model,'<i');node=find_node(r,get(outer+0x30,'<Q'),get(source+0x2c8,'<B'),'<B') if outer else 0
   outer_present.append(bool(outer));vendor_present.append(bool(node));models.append([str(get(node+0x28+a*8,'<Q')) for a in range(2)] if node else [None,None])
  cfg=get(obj+0x110,'<Q');profile=get(obj+0x10,'<Q');mode=get(obj+0xf0,'<I');level=get(source+0x2b7,'<B')
  if mode>255:raise ValueError('unbounded ink profile mode')
  index=mode*6+level*2;vendor=get(source+0x400,'<Q');db=get(0xc2e238,'<Q');dbsize=max(0x28,0x14c+level*8);scale=get(obj+0x108,'<Q');disabled=get(obj+0x260,'<Q')
  mapping=[]
  for a in range(2):
   pointer=get(obj+0x838+a*8,'<Q');mapping.append(list(r.uc.mem_read(pointer,12)) if pointer else [255]*12)
  q.update(op='ink',row_alias=0xe80,regions_full=[list(r.read(table+i*8+4,'<4B')) for i in range(get(obj+0x240,'<I'))],outer_present=outer_present,vendor_present=vendor_present,models=models,rows=bytes(r.uc.mem_read(scratch+0xe80,160)).hex(),scratch=list(r.read(scratch+0xf60,'<2Q')),scales=list(r.read(scale+0x58,'<2I')),invalid_methods=list(r.read(0x5fbd0,'<4I')),settings=list(r.uc.mem_read(cfg,max(0xb1e,0x972+index))),profile=list(r.uc.mem_read(profile,max(0x130,0x106+index,0x120+mode*8))),ink_source=bytes(r.uc.mem_read(source,0x408)).hex(),ink_out=bytes(r.uc.mem_read(out,0x128)).hex(),ink_scratch=bytes(r.uc.mem_read(scratch,0x1000)).hex(),position=[get(xptr,'<Q'),get(yptr,'<Q')],database=list(r.uc.mem_read(db,dbsize)),border_mapping=mapping,border_limit=get(0x25ec58,'<Q'),border_high_negative=get(0x280f70,'<Q'),border_low_clip=list(r.read(0x5df30,'<2Q')),border_thresholds=list(r.read(profile+0xc,'<2I')),ring_margin=get(cfg+0x4cc,'<I'),tip_margin=get(cfg+0x4d0,'<I'),epsilon=get(0x7e648,'<Q'),degrees=get(0x12a668,'<Q'),negative_epsilon=get(0x12a670,'<Q'),tilt_enabled=bool(get(cfg+0x4e1,'<B')),power_coefficients=list(r.read(profile+mode*8+0x118,'<2I')),tail_allowed=bool(vendor and get(vendor+6,'<B')),near_enabled=bool(get(get(0xc2e3b8,'<Q'),'<B')),border_enabled=bool(get(get(0xc2e3c0,'<Q'),'<B')),disable_prediction=bool(disabled and get(disabled,'<B')),roi=[list(r.read(get(source+0x298,'<Q')+a*2,'<2B')) for a in range(2)],border_defaults=bytes(r.uc.mem_read(0x12a678,8)).hex(),history_categories=list(r.read(0x2a3a14,'<3I')),history_previous=list(r.read(0x56110,'<2Q')),report_scales=list(r.read(scale+0x60,'<2I')),center_raw=bytes(r.uc.mem_read(raw,0x600)).hex(),ring_centers=[ringx&255,ringy&255])
  return q
 def ink(r,programs,scratch,obj,source,xptr,yptr,out,raw,ringx,ringy):
  q=ink_query(r,scratch,obj,source,xptr,yptr,out,raw,ringx,ringy);get=lambda p,f:r.read(p,f)[0];db=get(0xc2e238,'<Q');dbsize=len(q['database']);error=None
  try:original_ink(r,programs,scratch,obj,source,xptr,yptr,out,raw,ringx,ringy)
  except ValueError as e:error=str(e)
  expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),source=bytes(r.uc.mem_read(source,0x408)).hex(),raw=bytes(r.uc.mem_read(get(source+0x290,'<Q'),0x600)).hex(),out=bytes(r.uc.mem_read(out,0x128)).hex(),position=[get(xptr,'<Q'),get(yptr,'<Q')],scratch=bytes(r.uc.mem_read(scratch,0x1000)).hex(),database=list(r.uc.mem_read(db,dbsize)),error=error))
  compare(q,expected,'feature_flow_ink')
 if include_position or include_beacon or include_analog or include_pressure:
  from position_flow_bridge import replacement
  position_replacements=replacement(ink_query,compare)
 else:position_replacements=[]
 from outer_flow_bridge import replacements as outer_replacements
 from pressure_flow_bridge import replacement as pressure_replacement
 return (pressure_replacement(compare,analog_record) if include_pressure else [])+outer_replacements(compare,position_record,include_beacon,include_analog or include_pressure)+position_replacements+[(original,run),(original_whole,whole),(original_xgb,xgboost)]+([(original_ink,ink)] if include_ink else [])
