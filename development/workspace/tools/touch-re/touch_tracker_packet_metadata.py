"""Retained per-panel tracker metadata assembled from decoded touch packets.

For each paired result, call finish() with that panel's retained general buffer
and the owned detector's irregular-event decision before pushing more packets.
Auxiliary-only firmware-report packets advance timing directly. This is the
fixed paired-panel/inactive-pen corpus path, not arbitrary unpaired routing."""
import struct
from touch_detector_input import DetectorPacketInputs


class TrackerPacketMetadata:
    def __init__(self,*,panel_geometry):
        self.inputs=DetectorPacketInputs(panel_geometry=panel_geometry)
        self.general=[bytearray(0xc0),bytearray(0xc0)]
        self.previous_sequence=0

    def push(self,packet):
        general=self.general[packet.region]
        general[7]=0
        general[0xd]=0
        general[0xb9]=int(packet.heat is not None)
        struct.pack_into('<I',general,0x10,10000)
        for update in packet.auxiliary:
            if update.error:
                raise ValueError('Invalid auxiliary metadata')
            if update.kind=='header':
                state,sequence,timestamp=update.values
                struct.pack_into('<IHBB',general,0,timestamp,sequence,state,1)
            elif update.kind=='irregular':
                kind,interval=update.values
                struct.pack_into('<I',general,8,interval)
                general[0xc:0xe]=bytes((kind,1))
            elif update.kind=='scan':
                interval,windows=update.values
                struct.pack_into('<I',general,0x10,interval)
                general[0x14]=len(windows)
                general[0x15:0x15+len(windows)]=bytes(windows)
            elif update.kind=='gain':
                general[0x40]=update.values[0]
            elif update.kind=='noise_pen':
                noise,pen=update.values
                general[0x41:0x43]=bytes((pen,noise))
            elif update.kind=='frequency_noise':
                _,values=update.values
                general[0x1f]=len(values)
                for i,value in enumerate(values):
                    struct.pack_into('<H',general,0x20+i*2,value)
        incoming=self.inputs.push(packet)
        if incoming is None:
            if packet.heat is None and any(u.kind=='firmware_blobs' for u in packet.auxiliary):
                self.finish(general)
            return None
        selected=incoming.region
        general=self.general[selected]
        panel=self.inputs.panels.panels[selected]
        struct.pack_into('<16H',general,0x20,*panel.noise)
        general[0x41:0x43]=bytes(panel.status)
        result=(incoming,bytes(general))
        return result

    def finish(self,general,detector_event=False):
        if detector_event:
            general[0xc:0xe]=bytes((0x34,1))
            general[8:12]=general[0x10:0x14]
        interval=struct.unpack_from('<I',general,0x10)[0]
        prior=struct.unpack_from('<I',general,8)[0]
        sequence=struct.unpack_from('<H',general,4)[0]
        if general[0xd]==1 and prior:
            interval=(interval+prior)&0xffffffff
        if (sequence-self.previous_sequence)&0xffffffff==2:
            interval=(interval+10000)&0xffffffff
            general[0xc]=0x34
        struct.pack_into('<I',general,8,interval)
        self.previous_sequence=sequence
