"""Standalone decoder for the touch-only Duo 2 capture envelope.

No vendor library, native memory layout, or emulator is required. This decodes
packets; it does not perform stateful panel pairing or contact detection.
"""
from dataclasses import dataclass
import struct
from touch_auxiliary import AuxiliaryUpdate,decode_auxiliary
from touch_capture import TOUCH_REPORT_REGIONS,heat_sections


@dataclass(frozen=True)
class FirmwareBlob:
    x: float
    y: float
    bounds: tuple
    classification: int
    noise: int
    flags: int
    border_flags: int
    age: int
    area: int


@dataclass(frozen=True)
class TouchPacket:
    region: int
    scan_time: int
    heat: bytes | None
    auxiliary: tuple
    skipped_sections: tuple


class AuxiliaryParseError(ValueError):
    def __init__(self,message,offset,code=None):
        super().__init__(f'{message} at byte {offset}')
        self.offset=offset
        self.code=code


def decode_record(record):
    """Decode one complete record; unknown supported-range types fail explicitly."""
    if len(record)<4:raise ValueError('Truncated auxiliary header')
    kind=record[0]
    if kind in (0,2,6,7,50):return decode_auxiliary(record)
    if kind in (35,52):return AuxiliaryUpdate('empty',())
    # Telemetry is retained byte-for-byte; this decoder does not interpret it.
    if kind==86:return AuxiliaryUpdate('telemetry_opaque',(bytes(record[4:]),))
    if kind==3:
        if len(record)<12:raise ValueError('Truncated topology record')
        fields=bytearray(record[4:12])
        if fields[7]>2:fields[7]=0
        return AuxiliaryUpdate('topology',(bytes(fields),))
    if kind==4:
        if len(record)<6:raise ValueError('Truncated frequency-noise record')
        count=record[4]
        if count>16:return AuxiliaryUpdate('frequency_noise',(),0x8000000f)
        if count and len(record)<6+count*4:raise ValueError('Truncated frequency-noise values')
        return AuxiliaryUpdate('frequency_noise',(record[5],tuple(struct.unpack_from('<H',record,8+i*4)[0] for i in range(count))))
    if kind==18:
        if len(record)<8:raise ValueError('Truncated firmware-blob header')
        count=record[4]
        if count>20:raise ValueError('Unsupported firmware-blob count')
        if len(record)<8+count*20:raise ValueError('Truncated firmware-blob records')
        blobs=[]
        for i in range(count):
            p=8+i*20;x,y=struct.unpack_from('<2f',record,p)
            blobs.append(FirmwareBlob(x,y,tuple(record[p+8:p+12]),*record[p+12:p+16],struct.unpack_from('<H',record,p+16)[0],record[p+18]))
        return AuxiliaryUpdate('firmware_blobs',(tuple(blobs),))
    raise ValueError(f'Unsupported auxiliary section {kind}')


def decode_auxiliary_stream(data):
    updates=[];skipped=[];offset=0;sections=0
    while offset<len(data):
        if len(data)-offset<4:raise AuxiliaryParseError('Truncated section header',offset)
        kind=data[offset];length=struct.unpack_from('<H',data,offset+2)[0]
        end=offset+4+length
        if end>len(data):raise AuxiliaryParseError('Section exceeds payload',offset)
        if kind>128:skipped.append(kind)
        else:
            if kind==0 and length==0:raise AuxiliaryParseError('Empty cycle header',offset,0x8000000c)
            try:update=decode_record(data[offset:end])
            except ValueError as exc:raise AuxiliaryParseError(str(exc),offset) from exc
            if update.error:raise AuxiliaryParseError('Invalid auxiliary fields',offset,update.error)
            updates.append(update)
        sections+=1
        if sections>100:raise AuxiliaryParseError('Section-count limit',offset,0x80000015)
        offset=end
    return tuple(updates),tuple(skipped)


def decode_touch_packet(frame):
    heat_offset,(aux_offset,aux_size)=heat_sections(frame)
    updates,skipped=decode_auxiliary_stream(frame[aux_offset:aux_offset+aux_size])
    return TouchPacket(TOUCH_REPORT_REGIONS[frame[0]],struct.unpack_from('<H',frame,1)[0],
                       None if heat_offset is None else bytes(frame[heat_offset+16:heat_offset+646]),updates,skipped)
