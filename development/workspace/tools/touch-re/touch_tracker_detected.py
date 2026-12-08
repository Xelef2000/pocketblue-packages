"""Owned detector-to-tracker coordinate preparation and report eligibility."""
from dataclasses import dataclass
import struct
from touch_geometry import antenna_to_mm,f32
from touch_coordinate_policy import aspect,offset_rotation,crop,add
from touch_stretch import region_for_position,stretch_contact
from touch_detection_palm_map import unsigned_coordinate


@dataclass(frozen=True)
class TrackerDetectedProfile:
    geometry: dict
    aspect: dict
    offsets: tuple
    sine: float
    cosine: float
    rotate: int
    offset: int
    region_offsets: tuple
    offset_axis: int
    topology: int
    region_axis: int
    region_length: float
    stretch: dict | None
    crop: dict
    weak_limit: int
    weak_mode: int
    weak_thresholds: tuple
    weak_rows: bytes


@dataclass
class TrackerDetectedState:
    dropped: int = 0

    def prepare(self,reports,*,profile,noise,single):
        if not reports:
            self.dropped=0
            return []
        incoming=[bytearray(report) for report in reports]
        for report in incoming:
            report[8:16]=report[:8]
            xy=tuple(antenna_to_mm(v,axis,**profile.geometry) for axis,v in enumerate(struct.unpack_from('<2f',report)))
            x,y,rejected=aspect(*xy,**profile.aspect)
            if rejected:
                report[0x2d]=0
                self.dropped=1
            struct.pack_into('<2f',report,0,x,y)
        if profile.rotate or profile.offset:
            for report in incoming:
                if not report[0x2d]:
                    continue
                xy=struct.unpack_from('<2f',report)
                offsets=list(profile.offsets)
                if profile.region_offsets:
                    region=region_for_position(xy,profile.topology,profile.region_axis,profile.region_length)
                    axis=profile.offset_axis
                    offsets[axis]=add(offsets[axis],profile.region_offsets[region])
                xy=offset_rotation(*xy,offsets,profile.sine,profile.cosine,profile.rotate,profile.offset)
                struct.pack_into('<2f',report,0,*xy)
        if profile.stretch is not None:
            for report in incoming:
                if report[0x2d]:
                    xy=stretch_contact(struct.unpack_from('<2f',report),struct.unpack_from('<f',report,0x10)[0],**profile.stretch)
                    struct.pack_into('<2f',report,0,*xy)
        for report in incoming:
            x,y,kept,_=crop(*struct.unpack_from('<2f',report),**profile.crop,prior=self.dropped,single=single)
            struct.pack_into('<2f',report,0,x,y)
            if not kept:
                report[0x2d]=0
            self.dropped=int(not kept)
        if single!=1:
            for report in incoming:
                if report[0x29]:
                    continue
                if profile.weak_mode in (0,2):
                    band=0
                    y=struct.unpack_from('<f',report,4)[0]
                    while band<len(profile.weak_thresholds) and not profile.weak_thresholds[band]<y:
                        band+=1
                else:
                    row=unsigned_coordinate(f32(struct.unpack_from('<f',report,12)[0]+.5))
                    band=profile.weak_rows[row]
                if profile.weak_limit<noise[band]:
                    report[0x2d]=0
        return [bytes(report) for report in incoming]
