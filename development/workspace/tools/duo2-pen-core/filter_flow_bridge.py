"""Sequential native filter selection/IIR/Kalman orchestration validation."""
import json,struct

def replacements(ask,worker,counts,path):
 import reference_position_hook as ref
 from pen_position_kalman import PositionKalman
 original=ref.make_reference_position;stream=path.open('x')
 def make(r):
  oracle,stats=original(r);filters={}
  reference_filters=dict(zip(oracle.__code__.co_freevars,(c.cell_contents for c in oracle.__closure__)))['filters']
  def run(obj,report,aux):
   get=lambda p,f:r.read(p,f)[0];cfg=get(obj,'<Q');speed=get(obj+0x10,'<Q');override=r.symbol('_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE')
   q=dict(data=bytes(r.uc.mem_read(obj,0x258)).hex(),aux=bytes(r.uc.mem_read(aux,0x2e)).hex(),report=bytes(r.uc.mem_read(report,0xc8)).hex(),settings=bytes(r.uc.mem_read(cfg,0x2e8)).hex(),speeds=list(r.read(speed+0x50,'<2I')),edge_override=get(override,'<I') if get(override+4,'<B') else None,normal_override=get(override+8,'<I') if get(override+12,'<B') else None,kalman=filters.get(obj));value=None;error=None
   try:value=oracle(obj,report,aux)
   except ValueError as e:error=str(e)
   expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,0x258)).hex(),aux=bytes(r.uc.mem_read(aux,0x2e)).hex(),value=[struct.unpack('<Q',struct.pack('<d',v))[0] for v in value] if value is not None else None,error=error))
   actual=ask(worker,q);counts['filter_flow']+=1
   if 'ok' not in actual:raise ValueError('native filter rejected snapshot: '+str(actual))
   filters[obj]=actual['ok']['kalman'];expected['ok']['kalman']=kalman_snapshot(reference_filters.get(obj))
   if counts['filter_flow']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
   if actual!=expected:raise ValueError('native complete filter differs from reference')
   if error:raise ValueError(error)
   return value
  return run,stats
 return [(original,make)]

def kalman_snapshot(stage):
 if stage is None:return None
 if hasattr(stage,'snapshot'):
  return stage.snapshot if stage.snapshot is not None else [None,[[struct.unpack('<Q',struct.pack('<d',.1 if i==j else 0.))[0] for j in range(4)] for i in range(4)],0,0,[0,0],0]
 word=lambda v:struct.unpack('<Q',struct.pack('<d',v))[0]
 return [list(map(word,stage.state)) if stage.state is not None else None,[list(map(word,row)) for row in stage.covariance],word(stage.measurement),word(stage.speed),list(map(word,stage.previous_xy)),stage.previous_counter]
