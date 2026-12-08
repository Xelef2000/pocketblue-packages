"""Paired detector heat, noise and scan windows from decoded packets.

    Single-touch/unpaired routing and downstream handoff feedback are external.
"""
from dataclasses import dataclass
from touch_panel_stream import PanelStream


@dataclass(frozen=True)
class DetectorInput:
    packet_index: int
    region: int
    sequence: int
    heat: bytes
    noise: tuple
    rows: bytes


class DetectorPacketInputs:
    def __init__(self, *, panel_geometry):
        if not panel_geometry.get('vertical', True) or panel_geometry.get('stride', 288) != 288:
            raise ValueError('Only vertical paired geometry with stride 288 is supported')
        self.panels = PanelStream(**panel_geometry)
        self.height = 2*panel_geometry['row_count']
        self.windows = [bytes(256), bytes(256)]

    def push(self, packet):
        windows = self.windows[packet.region] if packet.region in (0, 1) else b''
        for update in packet.auxiliary:
            if update.error:
                raise ValueError('Cannot apply invalid auxiliary data')
            if update.kind == 'scan':
                _, values = update.values
                if len(values) > 10:
                    raise ValueError('Too many scan windows')
                windows = bytes(values)+windows[len(values):]
        paired = self.panels.push(packet)
        self.windows[packet.region] = windows
        if paired is None:
            return None
        region, panel = paired
        size = (self.height+1)*288
        return DetectorInput(self.panels.packet_count, region, panel.cycle,
                             panel.heat[:size].ljust(size, b'\0'),
                             panel.noise[:panel.noise_count], self.windows[region])
