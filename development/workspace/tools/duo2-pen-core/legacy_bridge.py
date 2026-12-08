"""Offline legacy digital state substitution."""
def replacements(ask,worker,counts):
 import pen_legacy_flow
 class Legacy:
  def __init__(self,data):self.data=bytearray(data)
  def request(self,action):
   counts['legacy_'+action['op']]+=1;r=ask(worker,dict(data=bytes(self.data).hex(),actions=[action]))
   if 'error' in r:raise ValueError(r['error'])
   state=r['ok'][0];self.data[:]=bytes.fromhex(state['data'])
   if state['error'] is not None:raise ValueError(state['error'])
   return bytearray.fromhex(state['output'])
  def reset(self):self.request(dict(op='reset',output=bytes(16).hex()))
  def update(self,output,mode,magnitudes,signals,threshold,mappings):return self.request(dict(op='update',output=bytes(output).hex(),mode=mode,magnitudes=list(magnitudes),signals=list(signals),threshold=threshold,mappings=list(mappings)))
 return [(pen_legacy_flow.LegacyDigital,Legacy)]
