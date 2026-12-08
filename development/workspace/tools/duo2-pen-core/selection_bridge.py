"""Offline edge and pre-solver native stage substitutions."""
def replacements(ask,worker,counts):
 import pen_edge_samples,pen_edge_gate,pen_model_area,pen_amplitude_criteria
 def request(q):
  counts['selection_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError(r['error'])
  return r['ok']
 def samples(antenna,lower,upper,tip_window_antenna,ring_window_antenna):
  s=request(dict(op='samples',antenna=antenna,lower=lower,upper=upper,tip=tip_window_antenna,ring=ring_window_antenna))
  for k in ('tip','cross_tip','ring'):s[k]=tuple(s[k])
  return pen_edge_samples.EdgeSamples(**s)
 def refresh(antenna,lower,upper,method):return request(dict(op='refresh',antenna=antenna,lower=lower,upper=upper,method=method))
 def area(current,reference,regions,stitched_axis=0,antenna_regions=()):return request(dict(op='area',current=list(current),reference=list(reference),regions=[list(r) for r in regions],stitched=stitched_axis,lookup=list(antenna_regions),flip=[0,0],swap=0))
 def edge(current,reference,regions,stitched_axis=0,antenna_regions=(),flip_axes=(0,0),swap_axes=0):return tuple(request(dict(op='edge',current=list(current),reference=list(reference),regions=[list(r) for r in regions],stitched=stitched_axis,lookup=list(antenna_regions),flip=list(flip_axes),swap=swap_axes)))
 def amplitude(data,profile,config,axis,bins,flags,vendor,stitched):
  s=request(dict(op='amplitude',data=bytes(data).hex(),profile=list(profile),config=list(config),axis=axis,bins=bins,flags=[x&255 for x in flags],vendor=vendor,stitched=stitched&255));data[:]=bytes.fromhex(s['data']);return s['result']
 return [(pen_edge_samples.select_samples,samples),(pen_edge_gate.should_refresh,refresh),(pen_model_area.model_area,area),(pen_model_area.near_edge_model,edge),(pen_amplitude_criteria.amplitude_criteria,amplitude)]
