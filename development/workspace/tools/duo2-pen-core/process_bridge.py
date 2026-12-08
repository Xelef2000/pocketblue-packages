"""Offline process initialization/reset substitution; addresses are inert tokens."""
def replacements(ask,worker,counts):
 import pen_process_init,pen_process_helpers,pen_process_reset
 def request(q):
  counts['process_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError(r['error'])
  return r['ok']
 def height(left_power,right_power,mode,high,low):return request(dict(op='height',left=left_power,right=right_power,mode=mode,high=high,low=low))
 def magnitudes(source,process_output,result,source_address,mode_table):
  r=request(dict(op='magnitudes',source=bytes(source).hex(),output=bytes(process_output).hex(),result=bytes(result).hex(),address=source_address,modes=list(mode_table)));result[:]=bytes.fromhex(r['result'])
  if r['error'] is not None:raise ValueError(r['error'])
 def initialize(data,source,output,cfg,enabled,tables,counts,regions,source_address):
  r=request(dict(op='initialize',data=bytes(data).hex(),source=bytes(source).hex(),output=bytes(output).hex(),cfg=bytes(cfg).hex(),enabled=list(enabled),tables=[list(t) for t in tables],counts=list(counts),regions=[list(v) for v in regions],address=source_address));data[:]=bytes.fromhex(r['data']);source[:]=bytes.fromhex(r['source']);output[:]=bytes.fromhex(r['output'])
  if r['error'] is not None:raise ValueError(r['error'])
 def reset(data,output,border_default):
  r=request(dict(op='reset',data=bytes(data).hex(),output=bytes(output).hex(),border=list(border_default)));data[:]=bytes.fromhex(r['data']);output[:]=bytes.fromhex(r['output'])
  if r['error'] is not None:raise ValueError(r['error'])
 return [(pen_process_init.initialize,initialize),(pen_process_helpers.hover_height,height),(pen_process_helpers.prepare_magnitudes,magnitudes),(pen_process_reset.reset_processing,reset)]
