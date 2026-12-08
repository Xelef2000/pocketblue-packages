"""Native track-input, manager transition and allocation flow."""
import json

def replacements(ask,worker,counts,path):
 import reference_pen_track_input_hook as ref
 original=ref.run_track_input;stream=path.open('x')
 def run(r,obj,source,zero,output,current,scratch):
  get=lambda p,f:r.read(p,f)[0];cfg,scale=r.read(obj,'<2Q');display=get(obj+0x20,'<Q');offsets=get(obj+0x16e0,'<Q');split=get(obj+0x1550,'<Q');buffers,track_config=r.read(obj+0x1048,'<2Q');pointer=get(buffers+0xc80,'<Q')
  allocation=bytearray(r.uc.mem_read(pointer,0xc8)) if pointer else None
  if allocation is not None:allocation[0x18:0x20]=bytes(8)
  q=dict(op='flow',data=bytes(r.uc.mem_read(obj,0x1708)).hex(),config=bytes(r.uc.mem_read(cfg,0x280)).hex(),scaled=bool(get(scale,'<B')),display=bytes(r.uc.mem_read(display,0x58)).hex(),offsets=list(r.read(offsets,'<2I')),split=bytes(r.uc.mem_read(split,0x90)).hex(),track_config=bytes(r.uc.mem_read(track_config,0x30)).hex(),source=bytes(r.uc.mem_read(source,0x180)).hex(),zero=bytes(r.uc.mem_read(zero,0x4d)).hex(),current=bytes(r.uc.mem_read(current,0xc8)).hex(),prepared=bytes(r.uc.mem_read(scratch,0xb8)).hex(),allocation=allocation.hex() if allocation is not None else None)
  q.update(report_alias=pointer-obj if obj<=pointer<obj+0x1708 else None,pool_alias=buffers+0xc80-obj if obj<=buffers+0xc80<obj+0x1708 else None,next=get(pointer+0x18,'<Q') if pointer else 0)
  before=bytes(r.uc.mem_read(buffers+0xc80,12));status=None;error=None
  try:status=original(r,obj,source,zero,output,current,scratch)
  except ValueError as e:error=str(e)
  after=bytes(r.uc.mem_read(buffers+0xc80,12));calls=int(before!=after);report=get(output+8,'<Q') if error is None else 0
  expected=dict(ok=dict(data=bytes(r.uc.mem_read(obj,0x1708)).hex(),current=bytes(r.uc.mem_read(current,0xc8)).hex(),prepared=bytes(r.uc.mem_read(scratch,0xb8)).hex(),status=status,category=get(output,'<I') if status is not None and status!=0xffffffff else None,report=bytes(r.uc.mem_read(report,0xc8)).hex() if report else None,allocation_calls=calls,error=error))
  actual=ask(worker,q);counts['track_flow']+=1
  if counts['track_flow']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
  if actual!=expected:raise ValueError('native track flow differs from reference')
  if error:raise ValueError(error)
  return status
 return [(original,run)]
