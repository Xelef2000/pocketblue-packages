"""Owned per-frame track preparation, noise state and palm lifetime update."""
from dataclasses import dataclass
import struct
from touch_detection_init import pending_tick,age_palm_class


@dataclass
class PendingState:
    counter: int=0


def prepare_detector(store,palm,otfc,pending,*,sequence,noise,pen,source,pending_limit,pending_gate,high_noise_threshold):
    if otfc.enabled:
        pending.counter,gate,reset=pending_tick(pending.counter,pending_limit,pending_gate)
        otfc.allowed=(1,1,gate)
        if reset:otfc.aggregate=(255,0,255,0)
    for index in range(48):
        if not store.status(index):continue
        record=bytearray(store.records[index]);record[0x46:0x48]=bytes(2);ring=record[0x259]
        slot=0x78+ring*0x30;kind=struct.unpack_from('<I',record,slot)[0]
        previous=struct.unpack_from('<I',record,0x78+((ring+9)%10)*0x30)[0]
        kind,count=age_palm_class(kind,previous,struct.unpack_from('<H',record,0x2c)[0],record[0x45])
        struct.pack_into('<I',record,slot,kind);record[0x45]=count;store.records[index]=bytes(record)
    maximum=max(noise,default=0);high=int(bool(noise) and maximum>high_noise_threshold)
    palm.advance(sequence,pen=pen,source=source);palm.decay(sequence)
    return maximum,high
