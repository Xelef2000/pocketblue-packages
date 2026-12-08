"""Offline zero-force snapshots and caller-owned history/calibration storage."""
import struct

def replacements(ask,worker,counts):
 import reference_pen_zero_force_hook as hook
 import pen_zero_force_input
 def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
 def double(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
 def number(v):return struct.unpack('<f',struct.pack('<I',v))[0]
 def prepare(source,pressure_enabled):
  counts['zero_prepare']+=1;r=ask(worker,dict(op='prepare',source=source.hex(),enabled=pressure_enabled))
  if 'error' in r:raise ValueError('Rust zero input rejected')
  return bytearray.fromhex(r['ok'])
 def run(r,obj,source,output):
  data=bytearray(r.uc.mem_read(obj,0x2f8));pressure,cfg=struct.unpack_from('<2Q',data);lists=hook.histories(r,obj);curve=r.read(pressure+0x1c,'<I4h');source_data=bytes(r.uc.mem_read(source,0x28));struct.pack_into('<Q',data,0x2f0,output+6)
  if source_data[0x1e] in (0,1,2,5):struct.pack_into('<Q',data,0x2d8,output+6)
  q=dict(data=data.hex(),config=bytes(r.uc.mem_read(cfg,0x30)).hex(),distance_config=bytes(r.uc.mem_read(r.read(obj+0x100,'<Q')[0],0x18)).hex(),curve=[curve[0],curve[1:]],coefficients=[[word(v) for v in row] for row in hook.coefficients(r)],histories=[v for p,v in lists],decay=double(r.read(0x1a2a60,'<d')[0]),gain=double(r.read(0x24ddd0,'<d')[0]),exit_factor=double(r.read(0x26f978,'<d')[0]),actions=[source_data.hex()])
  counts['zero_update']+=1;response=ask(worker,q)
  if 'error' in response:raise ValueError('Rust zero rejected snapshot: '+str(response))
  state=response['ok'][0]
  if 'error' in state['result']:raise ValueError('Rust zero rejected state')
  data=bytearray.fromhex(state['data'])
  for offset,(nodes,before),values in zip((0x10,0x28,0x40),lists,state['histories']):
   while len(nodes)<len(values):nodes.append(r.alloc(0x18))
   nodes=nodes[:len(values)];head=obj+offset
   for i,(pointer,value) in enumerate(zip(nodes,values)):r.write(pointer,'<2QH',nodes[i+1] if i+1<len(nodes) else head,nodes[i-1] if i else head,value)
   struct.pack_into('<3Q',data,offset,nodes[0] if nodes else head,nodes[-1] if nodes else head,len(nodes))
  for db,offset,value in [(cfg+0x2c,0x25,state['voltage']),(struct.unpack_from('<Q',data,0x108)[0]+0x2c,0x2a,state['average'])]:
   if value is not None:
    index=r.read(db+0x1b,'<B')[0]
    if index>=8:raise ValueError('Unbounded recent pen index')
    r.write(db+index*29+offset,'<Bf',1,number(value));r.write(db+0x10,'<I',(r.read(db+0x10,'<I')[0]+1)&0xffffffff)
  r.uc.mem_write(obj,bytes(data));r.uc.mem_write(output,bytes.fromhex(state['result']['ok']))
 return [(hook.run_zero_force,run),(pen_zero_force_input.prepare_zero_force,prepare)]
