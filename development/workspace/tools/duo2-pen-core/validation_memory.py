"""Bounded memory fixture for calling the unmodified Python reference helpers."""
import struct
class Memory:
 def __init__(self,regions,constants=None):self.regions=regions;self.constants=constants or {};self.uc=self
 def locate(self,p,n):
  for base,b in self.regions.items():
   if base<=p and p+n<=base+len(b):return b,p-base
  raise ValueError('unmapped validation memory '+hex(p))
 def read(self,p,fmt):
  if p in self.constants:return self.constants[p]
  b,o=self.locate(p,struct.calcsize(fmt));return struct.unpack_from(fmt,b,o)
 def write(self,p,fmt,*values):
  if p in self.constants:self.constants[p]=values;return
  b,o=self.locate(p,struct.calcsize(fmt));struct.pack_into(fmt,b,o,*values)
 def mem_read(self,p,n):b,o=self.locate(p,n);return bytes(b[o:o+n])
 def mem_write(self,p,value):b,o=self.locate(p,len(value));b[o:o+len(value)]=value
