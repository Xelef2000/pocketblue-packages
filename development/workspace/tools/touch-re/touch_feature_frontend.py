"""Packet-to-feature/score pipeline with explicit external detector context.

This carries feature/topography scratch between paired frames. Palm lifetime,
pen position, detector matching and final contact tracking are not derived here.
"""
from dataclasses import dataclass,replace
from touch_frontend import PairedSegmenter
from touch_segmentation import SegmentationProfile
from touch_owned_features import FeatureProfile,extract_features
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel,classify_features


@dataclass(frozen=True)
class FeatureFrame:
    segmentation: object
    features: object | None
    classification: object | None


class PairedFeatureClassifier:
    def __init__(self, *, segmenter, feature_profile, classifier_profile,
                 high_noise_threshold, bias=0., virtual_region=None):
        self.segmenter=segmenter
        self.feature_profile=feature_profile
        self.classifier_profile=classifier_profile
        self.high_noise_threshold=high_noise_threshold
        self.bias=bias
        self.virtual_region=virtual_region

    def push(self,packet,*,palm_active,pen_position):
        frame=self.segmenter.push(packet)
        if frame is None:return None
        if frame.result.status:return FeatureFrame(frame,None,None)
        features=extract_features(frame.result.scan,width=self.segmenter.width,height=self.segmenter.height,
            profile=self.feature_profile,palm_active=palm_active,pen_position=pen_position)
        self.segmenter.profile=replace(self.segmenter.profile,vectors=features.vectors)
        if features.status:return FeatureFrame(frame,features,None)
        panel=self.segmenter.panels.panels[frame.region]
        high_noise=int(bool(panel.noise_count) and frame.noise>self.high_noise_threshold)
        classified=classify_features(features,signals=self.segmenter.profile.signals,
            profile=self.classifier_profile,height=self.segmenter.height,high_noise=high_noise,
            palm_active=palm_active,bias=self.bias,virtual_region=self.virtual_region)
        return FeatureFrame(frame,features,classified)


def from_research_profile(record):
    if record.get('format')!='duo2-feature-research-profile-v1':
        raise ValueError('Unsupported feature profile format')
    classifier=dict(record['classifier_profile'])
    classifier['models']=tuple(QuadraticModel(**model) for model in classifier['models'])
    classifier['thumbs']=tuple(ThumbModel(**model) for model in classifier['thumbs'])
    return PairedFeatureClassifier(segmenter=PairedSegmenter(profile=SegmentationProfile(**record['profile']),
        width=record['width'],height=record['height'],panel_geometry=record['panel']),
        feature_profile=FeatureProfile(**record['feature_profile']),classifier_profile=ClassifierProfile(**classifier),
        high_noise_threshold=record['high_noise_threshold'],bias=record['bias'],virtual_region=record['virtual_region'])
