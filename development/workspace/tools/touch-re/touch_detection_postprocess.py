"""Owned detector track retirement and palm/proximity bookkeeping.

The recovered 59-byte bookkeeping schema retains overlap between the list and
sequence/counter fields. It is owned storage, not a view into native memory.
"""
import struct


class DetectionPostprocess:
    def __init__(self):
        self.state=bytes(59)

    def run(self,store,palm):
        state=bytearray(self.state)
        struct.pack_into('<3HB2B',state,48,palm.remaining,palm.current,palm.previous,palm.active,0,0)
        index=0;free=0
        if store.allocated:
            while True:
                status=store.status(index)
                if status==3:store.set_status(index,0);status=store.status(index)
                if status==0:
                    if index>=47:break
                    free+=1
                else:
                    record=bytearray(store.records[index]);record[0x40]=0;store.records[index]=bytes(record)
                    if status!=4:
                        kind=store.snapshot(index).kind
                        count=state[56]
                        if kind==5:
                            count=(count+1)&255;state[56]=count;state[count]=index
                        elif kind==1:
                            state[count]=index
                            state[56]=(state[56]+1)&255;state[55]=(state[55]+1)&255
                            struct.pack_into('<H',state,52,struct.unpack_from('<H',state,50)[0])
                            struct.pack_into('<H',state,48,palm.profile.duration)
                index+=1
                if index>=store.allocated+free:break
        palm.remaining,palm.current,palm.previous=struct.unpack_from('<3H',state,48)
        palm.active=state[54];self.state=bytes(state)
        return state[55],state[56]
