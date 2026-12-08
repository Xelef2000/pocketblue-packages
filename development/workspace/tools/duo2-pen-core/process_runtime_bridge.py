"""Whole native beacon/analog processing integration against the offline oracle."""
import copy,json
contexts=[]
defaults={}
def observe(worker,q):
 if not contexts:return
 c=contexts[-1];op=q.get('op')
 if op=='initialize':c['initialize']=copy.deepcopy(q)
 elif op=='height':c['hover_thresholds']=[q['high'],q['low']]
 elif op=='common':c['power']=copy.deepcopy(q)
 elif op=='magnitudes':c['magnitude_modes']=q['modes']
 elif op=='beacon_prepare':c['region']=q['region']
 elif op=='flow' and 'calibration' in q:c['magnitudes']=copy.deepcopy(q)
 elif op=='flow' and 'output_token' in q:c['analog']=copy.deepcopy(q)
 elif op=='beacon':c['beacon']=copy.deepcopy(q)
 elif op=='pressure_flow':c['pressure']=copy.deepcopy(q)
 elif op=='position' and 'process_query' not in q:c['position_query']=copy.deepcopy(q)
def replacements(ask,worker,counts,path):
 import reference_pen_process_flow_hook as ref
 original=ref.make_process_flow;stream=path.open('x')
 def make(r):
  oracle=original(r)
  def run(obj,out,source):
   get=lambda p,f:r.read(p,f)[0];db=get(0xc2e238,'<Q')
   c=dict(object_token=obj,state=bytes(r.uc.mem_read(obj,0x169a)).hex(),source=bytes(r.uc.mem_read(source,0x1352)).hex(),output=bytes(r.uc.mem_read(out,0x180)).hex(),database=list(r.uc.mem_read(db,0x170)),contact=bytes(r.uc.mem_read(get(obj+0x1548,'<Q'),13)).hex(),border_defaults=bytes(r.uc.mem_read(0x12a678,8)).hex(),legacy_threshold=get(get(obj+0xe38,'<Q')+0xe0,'<I'),legacy_mappings=list(r.read(get(obj+0xe38,'<Q')+0x24c,'<2B')),initial_last=get(get(0xc2e978,'<Q'),'<I'),initial_history=list(r.read(get(0xc2e980,'<Q'),'<4I')));contexts.append(c)
   try:result=oracle(obj,out,source)
   finally:contexts.pop()
   keys=('hover_thresholds','power','magnitude_modes','region','magnitudes','analog','beacon','pressure','position_query')
   for k in keys:
    if k in c:defaults[k]=c[k]
    elif k in defaults:c[k]=copy.deepcopy(defaults[k])
   if 'initialize' in c and all(k in c for k in keys):
    q=c.pop('position_query');q['process_query']=c
    last=get(get(0xc2e978,'<Q'),'<I');history=list(r.read(get(0xc2e980,'<Q'),'<4I'))
    expected=dict(ok=dict(state=bytes(r.uc.mem_read(obj,0x169a)).hex(),source=bytes(r.uc.mem_read(source,0x1352)).hex(),output=bytes(r.uc.mem_read(out,0x180)).hex(),database=list(r.uc.mem_read(db,0x170)),last=last,history=history,error=None));actual=ask(worker,q);counts['process_runtime']+=1
    if counts['process_runtime']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
    if actual!=expected:raise ValueError('native concrete signal runtime differs from reference')
   return result
  return run
 return [(original,make)]
