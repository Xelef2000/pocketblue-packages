"""Offline digital state ownership substitution."""
def replacements(ask,worker,counts):
 import pen_hasta_digital,pen_digital_post
 class Hasta:
  def __init__(self,data,thresholds):self.data=bytearray(data);self.thresholds=thresholds
  def request(self,action):
   counts['digital_'+action['op']]+=1;r=ask(worker,dict(data=bytes(self.data).hex(),thresholds=self.thresholds,actions=[action]))
   if 'error' in r:raise ValueError(r['error'])
   state=r['ok'][0];self.data[:]=bytes.fromhex(state['data'])
   if state['error'] is not None:raise ValueError(state['error'])
   return bytearray.fromhex(state['output'])
  def no_detection(self,output):return self.request(dict(op='none',output=bytes(output).hex()))
  def run(self,output,bits,powers,count,mode,valid,cycle):return self.request(dict(op='run',output=bytes(output).hex(),bits=list(bits),powers=list(powers),count=count,mode=mode,valid=bool(valid),cycle=cycle))
 class Post:
  def __init__(self,data,mappings,thresholds):self.data=bytearray(data);self.mappings=mappings;self.thresholds=thresholds
  def update(self,source):
   counts['digital_post']+=1;r=ask(worker,dict(kind='post',data=bytes(self.data).hex(),mappings=list(self.mappings),thresholds=list(self.thresholds),actions=[dict(source=bytes(source).hex())]))
   if 'error' in r:raise ValueError(r['error'])
   state=r['ok'][0];self.data[:]=bytes.fromhex(state['data'])
   if state['error'] is not None:raise ValueError(state['error'])
 return [(pen_hasta_digital.HastaDigital,Hasta),(pen_digital_post.DigitalPost,Post)]
