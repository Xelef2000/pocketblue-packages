"""Offline signal feature replacement; float words preserve transport precision."""
import struct

def replacements(ask,worker,counts):
 import pen_ring_features,pen_voltage_normalization,pen_model_features,pen_edge_ratios,pen_cross_features,pen_tip_normalizer,pen_analog_zero_features
 def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
 def single(v):return struct.unpack('<I',struct.pack('<f',v))[0]
 def value(v):return struct.unpack('<d',struct.pack('<Q',v))[0]
 def scalar(v):return struct.unpack('<f',struct.pack('<I',v))[0]
 def words(v):return list(map(word,v))
 def singles(v):return list(map(single,v))
 def request(q):
  counts['features_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError('Rust feature rejected input: '+str(r))
  return r['ok']
 def ring(samples):return tuple(map(value,request(dict(op='ring',samples=samples))))
 def voltage(voltage,reference,tip,ring):return tuple([[value(x) for x in a] for a in s] for s in request(dict(op='voltage',voltage=word(voltage),reference=word(reference),signals=[tip,ring])))
 def model(tip,slope,moment,coarse,ring_position,reference_index,antenna,antenna_offset,auxiliary):return {int(k):value(v) for k,v in request(dict(op='model',tip=words(tip),slope=words(slope),moment=words(moment),coarse=word(coarse),ring_position=word(ring_position),reference=reference_index,antenna=antenna,offset=antenna_offset,auxiliary=word(auxiliary))).items()}
 def edge(tip,cross_tip,ring,far_ring,gain):return tuple(map(value,request(dict(op='edge',tip=words(tip),cross=words(cross_tip),ring=words(ring),far=word(far_ring),gain=word(gain)))))
 def cross(tip,ring):return tuple(map(value,request(dict(op='cross',tip=words(tip),ring=words(ring)))))
 def tip(amplitudes,methods,history,active,phase):
  v,h,a,m=request(dict(op='tip',amplitudes=words(amplitudes),methods=methods,history=words(history),active=active,phase=phase));return value(v),tuple(map(value,h)),a,tuple(m)
 def moments(values,previous):return list(map(scalar,request(dict(op='moments',values=singles(values),previous=singles(previous)))))
 def features(m,offsets):return list(map(scalar,request(dict(op='features',moments=singles(m),offsets=words(offsets)))))
 def quadratic(v):return list(map(scalar,request(dict(op='quadratic',values=singles(v)))))
 return [(pen_ring_features.normalize_ring,ring),(pen_voltage_normalization.normalize,voltage),(pen_model_features.model_features_samples,model),(pen_edge_ratios.edge_ratios,edge),(pen_cross_features.cross_features,cross),(pen_tip_normalizer.tip_normalizer,tip),(pen_analog_zero_features.moments,moments),(pen_analog_zero_features.features,features),(pen_analog_zero_features.quadratic,quadratic)]
