"""Offline outbound manager replacement preserving report-object identity."""
def replacements(ask,worker,counts):
 import pen_report_manager
 class Manager:
  def __init__(self,data,split_config):self.data=bytearray(data);self.split_config=bytes(split_config)
  def reset(self):pass
  def update(self,output,reports,pending,current,enabled):
   objects=[];ids={}
   def index(v):
    if id(v) not in ids:ids[id(v)]=len(objects);objects.append(v)
    return ids[id(v)]
   reports_ids=list(map(index,reports));pending_ids=list(map(index,pending))
   a=dict(output=output.hex(),objects=[v.hex() for v in objects],reports=reports_ids,pending=pending_ids,current=current.hex(),enabled=bool(enabled))
   counts['outbound_update']+=1
   r=ask(worker,dict(data=self.data.hex(),config=self.split_config.hex(),actions=[a]))
   if 'error' in r:raise ValueError('Rust outbound rejected input: '+str(r))
   r=r['ok'][0];self.data[:]=bytes.fromhex(r['data'])
   if 'error' in r['result']:raise ValueError('Rust outbound rejected state')
   r=r['result']['ok'];return bytearray.fromhex(r['output']),[objects[i] for i in r['freed']]
 return [(pen_report_manager.ReportManager,Manager)]
