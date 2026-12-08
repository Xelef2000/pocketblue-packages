"""Load explicit private research configuration and initial detector state."""
from touch_detector_pipeline import DetectorProfile,DetectorPipeline
from touch_segmentation import SegmentationProfile
from touch_owned_features import FeatureProfile
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel
from touch_detection_matching import MatchingProfile
from touch_detection_evidence import TransitionProfile,ReliefProfile
from touch_owned_classification import ClassPolicy
from touch_owned_cleaner import CleanerProfile
from touch_owned_unmatched import TapProfile
from touch_palm_state import PalmProfile
from touch_detector_post import DetectorPostProfile
from touch_owned_pen_rejection import PenRejectionProfile
from touch_owned_postpolicies import GripProfile
from touch_detector_reports import ReportProfile
from touch_detection_store import OtfcContext


def decode_bytes(record):
    if set(record)=={'__bytes__'}:return bytes.fromhex(record['__bytes__'])
    return record


def load_detector(record):
    if record.get('format')!='duo2-detector-research-profile-v1':raise ValueError('Unsupported detector profile format')
    p=dict(record['profile']);classifier=dict(p['classifier']);policy=dict(p['classification']);post=dict(p['post'])
    classifier['models']=tuple(QuadraticModel(**m) for m in classifier['models']);classifier['thumbs']=tuple(ThumbModel(**m) for m in classifier['thumbs'])
    policy['transitions']=tuple(tuple(TransitionProfile(**m) for m in row) for row in policy['transitions'])
    policy['relief']=tuple(ReliefProfile(**m) for m in policy['relief']);policy['cleaner']=CleanerProfile(**policy['cleaner'])
    post['pen']=PenRejectionProfile(**post['pen']);post['grip']=GripProfile(**post['grip']);post['reports']=ReportProfile(**post['reports'])
    p.update(segmentation=SegmentationProfile(**p['segmentation']),features=FeatureProfile(**p['features']),classifier=ClassifierProfile(**classifier),
        matching=MatchingProfile(**p['matching']),classification=ClassPolicy(**policy),tap=TapProfile(**p['tap']),palm=PalmProfile(**p['palm']),post=DetectorPostProfile(**post))
    state=record['initial_state'];otfc=dict(state['otfc'])
    otfc['aggregate']=tuple(otfc['aggregate']);otfc['allowed']=tuple(otfc['allowed'])
    pipeline=DetectorPipeline(profile=DetectorProfile(**p),otfc=OtfcContext(**otfc))
    for name in ('previous_sequence','blob_count'):setattr(pipeline,name,state[name])
    pipeline.store.records=list(state['tracks']);pipeline.store.active=state['active'];pipeline.store.allocated=state['allocated']
    for name in ('palm','pending','tap','pen'):
        for key,value in state[name].items():setattr(getattr(pipeline,name),key,value)
    pipeline.post.state=state['post'];pipeline.reports.data[:]=state['reports']
    return pipeline
