"""Offline solver state-transfer substitution."""
def replacements(ask,worker,counts):
 import pen_ls_transfer
 def request(obj,aux,output,raw,action):
  counts['transfer_'+action['op']]+=1
  r=ask(worker,dict(obj=bytes(obj).hex(),aux=bytes(aux).hex(),output=bytes(output).hex(),raw=bytes(raw).hex(),actions=[action]))
  if 'error' in r:raise ValueError(r['error'])
  return {k:bytes.fromhex(v) for k,v in r['ok'][0].items()}
 def create(obj,coordinates,auxiliary,source,output,centers,alternate,force,raw):
  result=request(obj,auxiliary,output,raw,dict(op='create',coordinates=bytes(coordinates).hex(),centers=list(centers),alternate=list(alternate),force=force&255));auxiliary[:]=result['aux']
 def store(obj,auxiliary,source,output,enabled,raw):
  result=request(obj,auxiliary,output,raw,dict(op='store',enabled=list(enabled)));obj[:]=result['obj'];output[:]=result['output'];raw[:]=result['raw']
 return [(pen_ls_transfer.create_aux,create),(pen_ls_transfer.store_aux,store)]
