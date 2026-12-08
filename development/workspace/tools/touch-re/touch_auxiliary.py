"""Portable decoding of fixed touch auxiliary records.

Input includes the four-byte auxiliary header. Returned names carry values,
not native offsets or pointers. Unrecognized types remain explicit; callers
must not silently treat them as supported touch/pen sections.
"""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class AuxiliaryUpdate:
    kind: str
    values: tuple
    error: int = 0


def decode_auxiliary(record):
    if len(record)<4:raise ValueError('Truncated auxiliary header')
    section=record[0];length=struct.unpack_from('<H',record,2)[0]
    kinds={0:('header',8),2:('irregular',8),6:('gain',4),7:('noise_pen',4),50:('scan',None)}
    if section not in kinds:raise ValueError(f'Unsupported auxiliary section {section}')
    kind,expected=kinds[section]
    if expected is not None and length!=expected:
        return AuxiliaryUpdate(kind,(),0x80000029 if section==0 else 0x80000030)
    needed=9 if section==50 else 4+expected
    if len(record)<needed:raise ValueError('Truncated auxiliary payload')
    if section==0:values=(record[5],struct.unpack_from('<H',record,6)[0],struct.unpack_from('<I',record,8)[0])
    elif section==2:values=(record[4],struct.unpack_from('<I',record,8)[0])
    elif section==6:values=tuple(record[4:7])
    elif section==7:values=tuple(record[4:6])
    else:
        count=record[8]
        if count>10:return AuxiliaryUpdate(kind,(),0x80000029)
        if len(record)<9+count:raise ValueError('Truncated scan-time list')
        values=(struct.unpack_from('<I',record,4)[0],tuple(record[9:9+count]))
    return AuxiliaryUpdate(kind,values)
