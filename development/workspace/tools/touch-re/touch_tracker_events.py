"""Owned sequence retirement, irregular intervals and event history."""
from dataclasses import dataclass
import struct
from touch_detection_sequence import sequence_gap
from touch_track_lifecycle import irregular_history
from touch_tracker_retirement import retire_old_tracks,force_close_tracks


@dataclass
class TrackerEventState:
    previous_sequence: int = 0
    previous_timing_sequence: int = 0
    consecutive: int = 0
    carried: int = 0

    def retire(self,store,sequence,*,previous_source):
        sequence &= 65535
        retire_old_tracks(store,previous_source=previous_source)
        forced=sequence_gap(self.previous_sequence,sequence)>=10
        if forced:
            force_close_tracks(store,previous_source=previous_source)
        self.previous_sequence=sequence
        return forced

    def timing(self,general,*,event=0):
        result=bytearray(general)
        sequence=struct.unpack_from('<H',result,4)[0]
        previous=struct.unpack_from('<I',result,8)[0]
        interval=struct.unpack_from('<I',result,16)[0]
        if result[13]==1 and previous:
            interval+=previous
            event=1
        if (sequence-self.previous_timing_sequence)&0xffffffff==2:
            interval+=10000
            result[12]=0x34
            event=1
        struct.pack_into('<I',result,8,interval&0xffffffff)
        self.previous_timing_sequence=sequence
        return bytes(result),event

    def history(self,event,enabled,firmware_count,detector_count):
        self.consecutive,self.carried=irregular_history(self.consecutive,event,enabled,firmware_count,detector_count)
        return self.consecutive,self.carried
