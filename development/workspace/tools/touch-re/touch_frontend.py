"""Decoded packets to paired heat and initial components, without native state.

Only paired touch inputs are processed. Unpaired/forced reports, later feature
processing, contact classification, tracking and host output remain out of scope.
"""
from dataclasses import dataclass, replace
from touch_panel_stream import PanelStream
from touch_segmentation import segment_heat


@dataclass(frozen=True)
class SegmentedFrame:
    packet_index: int
    cycle: int
    region: int
    heat: bytes
    noise: int
    result: object


class PairedSegmenter:
    def __init__(self, *, profile, width, height, panel_geometry):
        if (not panel_geometry.get('vertical', True)
                or panel_geometry.get('stride', 288) != 288
                or width != panel_geometry['dimension']
                or height != 2*panel_geometry['row_count']):
            raise ValueError('Only matching vertical paired geometry is supported')
        self.panels = PanelStream(**panel_geometry)
        self.profile = profile
        self.width, self.height = width, height
        self.frames = 0

    def push(self, packet):
        pair = self.panels.push(packet)
        if pair is None:
            return None
        region, panel = pair
        # Parser-owned plane storage ends at the active rows; the next row is
        # untouched padding in the supported full-frame profile.
        required = (self.height+1)*288
        heat = panel.heat[:required].ljust(required,b'\x00')
        noise = max(panel.noise[:panel.noise_count],default=0)
        result = segment_heat(heat,width=self.width,height=self.height,noise=noise,profile=self.profile)
        # Feature/topography passes also modify native neighbor scratch. This
        # frontend carries only its own segmentation state; the recording oracle
        # reports scratch differences separately from component outputs.
        self.profile = replace(self.profile,vectors=tuple(tuple(v) for v in result.scan.vectors))
        self.frames += 1
        return SegmentedFrame(self.panels.packet_count,panel.cycle,region,heat,noise,result)
