"""Composed owned detector postprocessing to tracker input reports."""
from dataclasses import dataclass
import struct
from touch_owned_pen_rejection import reject_pen
from touch_owned_proximity import propagate_proximity
from touch_owned_postpolicies import reject_grip,mark_terminal,suspend_active,pad_centers
from touch_detector_reports import assemble_reports,group_reports


@dataclass(frozen=True)
class DetectorPostProfile:
    pen: object
    grip: object
    reports: object
    suspension: bytes
    proximity_radii: tuple
    proximity_age: int
    padding_ratio: float
    padding_baselines: tuple
    virtual_baseline: float
    close_limits: tuple
    palm_mode: int


@dataclass
class DetectorPostFrame:
    heat: bytes
    labels: bytes
    parents: bytes
    rows: bytes
    noise: int
    high_noise: int
    source: int
    orientation_count: int
    mode: int
    blob_count: int
    pen: object
    virtual_region: tuple | None=None


def process_detector_post(store,blobs,reports,*,profile,frame,palm,palm_counts,pen_state,tap_context):
    def lookup(record):
        if not palm.profile.enabled or (profile.palm_mode==1 and not frame.pen.present) or tap_context.palm_gate:return False
        first,second=palm.lookup(struct.unpack_from('<2f',record,0x60+record[0x259]*0x30))
        return bool(first) and (profile.palm_mode==0 or bool(second))
    reject_pen(store,profile=profile.pen,state=pen_state,frame=frame.pen)
    propagate_proximity(store,blobs,radii=profile.proximity_radii,age_limit=profile.proximity_age,source=frame.source,
        orientation_count=frame.orientation_count,frame_mode=frame.mode,labels=frame.labels,parents=frame.parents,
        palm_count=palm_counts[0],proximity_count=palm_counts[1],palm_lookup=lookup)
    reject_grip(store,frame.blob_count,profile=profile.grip)
    mark_terminal(store)
    suspend_active(store,blobs,configuration=profile.suspension,posture=palm.active,frame_position=frame.pen.position,frame_flag=frame.pen.present,palm_lookup=lookup)
    selected=int(frame.high_noise==1)
    frame.labels=pad_centers(store,blobs,labels=frame.labels,heat=frame.heat,parents=frame.parents,
        signals=profile.reports.signals,dimensions=profile.reports.dimensions,ratio=profile.padding_ratio,
        baseline=profile.padding_baselines[selected],virtual_baseline=profile.virtual_baseline,high_noise=frame.high_noise,virtual_region=frame.virtual_region)
    assemble_reports(store,blobs,reports,profile=profile.reports,heat=frame.heat,labels=frame.labels,parents=frame.parents,rows=frame.rows,
        noise=frame.noise,source=frame.blob_count,posture=palm.active,virtual_region=frame.virtual_region,palm_lookup=lookup)
    return group_reports(store,reports,squared_limit=profile.close_limits[selected])
