"""Offline native interference-pattern state replacement."""
def replacements(ask,worker,counts):
 import pen_blackprint
 class BlackPrint:
  def __init__(self,data,cfg,roi,thresholds,signals,peaks,second,powers,dfts):
   self.data=bytearray(data);self.cfg=cfg;self.roi=roi;self.thresholds=thresholds;self.signals=signals;self.peaks=peaks;self.second=second;self.powers=powers;self.dfts=dfts
  def update(self,source,output):
   counts['blackprint_update']+=1
   r=ask(worker,dict(data=bytes(self.data).hex(),config=bytes(self.cfg).hex(),roi=list(self.roi),thresholds=list(self.thresholds),signals=[list(v) for v in self.signals],peaks=list(self.peaks),second=list(self.second),powers=list(self.powers),dfts=bytes(self.dfts).hex(),source=bytes(source).hex(),output=bytes(output).hex()))
   if 'error' in r:raise ValueError(r['error'])
   state=r['ok'];self.data[:]=bytes.fromhex(state['data']);output[:]=bytes.fromhex(state['output'])
   if state['error'] is not None:raise ValueError(state['error'])
 return [(pen_blackprint.BlackPrint,BlackPrint)]
