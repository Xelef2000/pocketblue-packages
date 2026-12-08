"""Explicit JSON codec for externally supplied tracker profiles; no dynamic imports."""
import base64
from dataclasses import fields,is_dataclass
from touch_tracker_pipeline import TrackerPipelineProfile
from touch_tracker_store import TrackerInitializationProfile
from touch_tracker_motion import MotionPrefixProfile
from touch_tracker_history import TrackerHistoryProfile
from touch_tracker_jitter import TrackerJitterProfile
from touch_tracker_kalman import TrackerKalmanProfile
from touch_tracker_update import TrackerUpdateProfile
from touch_tracker_groups import TrackerGroupProfile
from touch_tracker_detected import TrackerDetectedProfile
from touch_tracker_reports import TrackerReportProfile
from touch_tracker_post import TrackerPostProfile


TYPES={t.__name__:t for t in (TrackerPipelineProfile,TrackerInitializationProfile,MotionPrefixProfile,
    TrackerHistoryProfile,TrackerJitterProfile,TrackerKalmanProfile,TrackerUpdateProfile,
    TrackerGroupProfile,TrackerDetectedProfile,TrackerReportProfile,TrackerPostProfile)}


def encode(value):
    if is_dataclass(value):
        return {'$type':type(value).__name__,'fields':{f.name:encode(getattr(value,f.name)) for f in fields(value)}}
    if isinstance(value,bytes):return {'$bytes':base64.b64encode(value).decode('ascii')}
    if isinstance(value,tuple):return {'$tuple':[encode(v) for v in value]}
    if isinstance(value,list):return [encode(v) for v in value]
    if isinstance(value,dict):return {k:encode(v) for k,v in value.items()}
    return value


def decode(value):
    if '$type' in value:
        if value['$type'] not in TYPES:raise ValueError('Unknown tracker profile type')
        return TYPES[value['$type']](**value['fields'])
    if '$bytes' in value:return base64.b64decode(value['$bytes'],validate=True)
    if '$tuple' in value:return tuple(value['$tuple'])
    return value
