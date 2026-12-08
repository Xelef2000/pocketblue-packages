#!/usr/bin/env python3
"""Read selected geometry fields from local stock ELF project records.

Offsets traced from PrepareTouchInputStructure and InitCommonTrackingCfg.
No proprietary code executed, no binary edited, no runtime selection assumed.
"""
import argparse
import struct
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('library')
a=p.parse_args()
with open(a.library,'rb') as stream:
    data=stream.read()
if data[:6]!=b'\x7fELF\x02\x01':
    raise SystemExit('Expected little-endian ELF64')
phoff=struct.unpack_from('<Q',data,32)[0]
entsize,count=struct.unpack_from('<HH',data,54)
segments=[]
for i in range(count):
    typ,flags,offset,va,pa,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
    if typ==1: segments.append((va,filesz,offset))
symbols=subprocess.check_output(['nm','-D',a.library],text=True)
for line in symbols.splitlines():
    fields=line.split()
    if len(fields)!=3 or not fields[2].startswith('PS_CFG_DATA_'): continue
    address=int(fields[0],16)
    matches=[off+address-va for va,size,off in segments if va<=address and address+0x104<=va+size]
    if len(matches)!=1: raise ValueError('Unmapped record')
    base=matches[0]
    def read(fmt,off): return struct.unpack_from('<'+fmt,data,base+off)
    print(fields[2],hex(address),'project-id',read('H',6)[0],
          'counts@3c',read('HH',0x3c),'edge-counts@40',read('HH',0x40),
          'dimensions@54',read('IIII',0x54),'edge-scale@64',read('f',0x64)[0])
    if fields[2] == 'PS_CFG_DATA_Zeta':
        # SurfaceHeatProcessorLogic::Init passes record+0x870 as
        # TouchPostProcessingCfg. DetectedArray constructor uses +0x22c
        # for StretchingConfig; PerformStretchingForAllBlobs tests +0x4c.
        stretch = 0x870 + 0x22c
        print('  stretching stored enable byte', read('B', stretch + 0x4c)[0])
        print('  stored offset XY / offset-enabled',
              read('2f', 0x870 + 0x27c + 4), read('B', 0x870 + 0x27c + 0x15)[0])
        print('  detector radius smoothing/gain', read('2f', 0xef4 + 0xeac))
        for region in range(2):
            print('  stretching region', region, 'edge pairs L/R/T/B',
                  read('8f', stretch + 0xc + region * 0x20))
        for topology in range(3):
            offset = 0x3c + topology * 0x3c
            print('  topology', topology, 'counts', read('HH', offset),
                  'pitch-span xy', read('II', offset + 0x18),
                  'crop-span xy', read('II', offset + 0x20))
