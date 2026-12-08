"""Offline retained-hover snapshot bridge."""
def replacements(ask,worker,counts):
 import pen_highfreq_hover
 def update(data,source,profile,config,database,peaks):
  counts['hover_update']+=1
  r=ask(worker,dict(data=bytes(data).hex(),config=bytes(config).hex(),profile=bytes(profile).hex(),database=list(database),actions=[dict(source=bytes(source).hex(),peaks=[p&255 for p in peaks])]))
  if 'error' in r:raise ValueError(r['error'])
  state=r['ok'][0]
  if state['error'] is not None:raise ValueError(state['error'])
  data[:]=bytes.fromhex(state['data']);database[:]=bytes(state['database'])
 return [(pen_highfreq_hover.highfreq_hover,update)]
