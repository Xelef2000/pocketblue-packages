"""Offline analog zero-flow calibration extraction; no device persistence."""
def replacements(ask,worker,counts):
 import reference_pen_analog_zero_flow_hook as ref
 original=ref.make_analog_zero_flow
 def make(r):
  original(r) # Preserve the oracle allocator's scratch layout; no reference run.
  def run(obj,source,out):
   get=lambda p,f:r.read(p,f)[0];vendor=None;profile=bytes(0x165C);gain=0
   if get(source+0x95,'<B'):
    incoming=get(source+0x9D,'<B')
    if incoming<62:
     cfg=get(obj,'<Q');index=get(cfg+0x6FC0+incoming*2,'<H')
     if index!=65535 and index<get(cfg,'<I'):vendor=index
    level=get(source+0x94,'<B')
    if vendor is not None and level<3:
     profile=bytes(r.uc.mem_read(cfg+vendor*0x1658,0x165C));gain=get(get(0xC2E238,'<Q')+0x148+level*8,'<I')
   last=get(0xC2E978,'<Q');history=get(0xC2E980,'<Q')
   counts['analog_zero_flow']+=1
   reply=ask(worker,dict(op='flow',state=bytes(r.uc.mem_read(obj,0xB8)).hex(),source=bytes(r.uc.mem_read(source,0xB8)).hex(),out=bytes(r.uc.mem_read(out,24)).hex(),profile=profile.hex(),gain=gain,vendor=vendor,output_token=out,last=get(last,'<I'),history=list(r.read(history,'<4I'))))
   if 'error' in reply:raise ValueError(reply['error'])
   result=reply['ok'];r.uc.mem_write(obj,bytes.fromhex(result['state']));r.uc.mem_write(out,bytes.fromhex(result['out']));r.write(last,'<I',result['last']);r.write(history,'<4I',*result['history'])
   if result['error'] is not None:raise ValueError(result['error'])
  return run
 return [(original,make)]
