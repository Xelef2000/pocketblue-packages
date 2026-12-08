"""Offline native signal position bridge; no controller or output access."""
import struct,math

def replacements(ask,worker,counts):
 import pen_active_centroid,pen_centroid,pen_hover_com,pen_coarse_angles,pen_ant_convert,pen_antenna_region
 def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
 def value(v):return struct.unpack('<d',struct.pack('<Q',v))[0]
 def scalar(v):return struct.unpack('<f',struct.pack('<I',v))[0]
 def request(q):
  counts['centroid_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError(r['error'])
  return r['ok']
 def active(magnitudes,centres,peaks,powers,tail=False,power=math.pow):
  if power is not math.pow:raise ValueError('native centroid requires the default power provider')
  return tuple(map(value,request(dict(op='active',values=magnitudes,centres=centres,peaks=peaks,powers=list(map(word,powers)),tail=tail))))
 def tail(magnitudes,centre):return value(request(dict(op='tail',values=magnitudes,centre=centre)))
 def hover(powers,starts):
  r=request(dict(op='hover',values=powers,starts=starts));return None if r is None else list(map(scalar,r))
 def angles(x,y,scales,gain):return tuple(map(value,request(dict(op='angles',x=word(x),y=word(y),scales=list(map(word,scales)),gain=word(gain)))))
 def convert(value,scale,count,enabled,bypass,peak,width,gap,starts,edges,seam,flag):return tuple(request(dict(op='convert',value=word(value),scale=word(scale),count=count,enabled=bool(enabled),bypass=bypass,peak=peak&255,width=width,gap=gap,starts=starts,edges=edges,seam=seam,flag=flag)))
 def region(axis,antenna,counts,regions):return request(dict(op='region',axis=axis,antenna=antenna,counts=counts,regions=regions))
 return [(pen_active_centroid.active_centroids,active),(pen_centroid.tail_centroid,tail),(pen_hover_com.hover_com,hover),(pen_coarse_angles.coarse_angles,angles),(pen_ant_convert.convert_ant,convert),(pen_antenna_region.region_index,region)]
