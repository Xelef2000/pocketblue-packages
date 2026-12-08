"""Offline complete power assembly with caller-supplied private coefficients."""
def replacements(ask,worker,counts):
 import reference_direct_power as power_hook
 import reference_pen_common_position_hook as common_hook
 def invoke(r,obj,out,source,hover,ring,raw,op):
  cfg=r.read(r.read(0xC2E3A8,'<Q')[0],'<Q')[0]
  coefficients=[list(r.read(cfg+0x140+hover*16+a*8,'<2I')) for a in range(2)] if hover<=2 else [[0,0],[0,0]]
  counts['power_'+op]+=1
  reply=ask(worker,dict(op=op,state=bytes(r.uc.mem_read(obj,0x169A)).hex(),output=bytes(r.uc.mem_read(out,0x180)).hex(),source=bytes(r.uc.mem_read(source,0x1348)).hex(),raw=bytes(r.uc.mem_read(raw,0x600)).hex(),hover=hover,ring=bool(ring&1),coefficients=coefficients))
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(obj,bytes.fromhex(result['state']));r.uc.mem_write(out,bytes.fromhex(result['output']))
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 def power(r,obj,out,source,raw,hover,ring):return invoke(r,obj,out,source,hover,ring,raw,'assemble')
 def common(r,obj,out,source):
  hover=r.read(r.symbol('_ZN12PenHistoryDb9mInstanceE'),'<B')[0]
  invoke(r,obj,out,source,hover,0,source+0x558,'common')
 return [(power_hook.run_power,power),(common_hook.run_common_position,common)]
