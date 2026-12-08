"""Owned feature-to-score classification with external model parameters.

Four output scores retain numeric class indices. Palm/high-noise/bias/virtual
region context is explicit; no final contact acceptance or tracking is implied.
"""
from dataclasses import dataclass
from touch_classifier_input import classifier_input
from touch_likelihood import quadratic_score
from touch_classifier_tree import tree_scores,inside_virtual_area
from touch_thumb import thumb_scores


@dataclass(frozen=True)
class QuadraticModel:
    mean: tuple
    transform: tuple
    normalizer: float
    prior: float
    palm_prior: float
    maximum_count: int


@dataclass(frozen=True)
class ThumbModel:
    limits: tuple
    minimum_signal: float


@dataclass(frozen=True)
class ClassifierProfile:
    base_masks: tuple
    mode_masks: tuple
    models: tuple
    penalties: tuple
    small_limits: tuple
    small_scores: tuple
    thumbs: tuple
    edge_penalty: int
    thumb_biases: tuple


@dataclass(frozen=True)
class ClassifiedBlob:
    index: int
    scores: tuple
    path: tuple


@dataclass(frozen=True)
class ClassificationBatch:
    blobs: tuple
    occupied_rows: tuple
    occupied: bool


def classify_features(features, *, signals, profile, height, high_noise=0,
                      palm_active=0, bias=0., virtual_region=None):
    if len(profile.models)!=4 or len(profile.thumbs)!=3 or not 0<height<=288:
        raise ValueError('Invalid classifier model count or geometry')
    rows=[0]*((height+7)//8)
    classified=[]
    for index,feature in enumerate(features.blobs):
        blob=feature.component
        if not blob.label or blob.state&254==4:continue
        if not 0<=blob.bounds[1]<=blob.bounds[3]<height:
            raise ValueError('Blob outside classification rows')
        for row in range(blob.bounds[1],blob.bounds[3]+1):rows[row>>3]|=1<<(row&7)
        categorical=tuple(value for pair in feature.topography for value in pair)
        values,masks=classifier_input(feature.area,categorical,(*feature.shape,feature.halo),
            profile.base_masks,profile.mode_masks,high_noise)
        scores=[quadratic_score(values,masks,model.mean,model.transform,model.normalizer,
            model.palm_prior if palm_active==1 else model.prior,bias,blob.count,model.maximum_count)
            for model in profile.models]
        signal=signals[blob.minimum]
        def thumb(kind):
            model=profile.thumbs[kind]
            return thumb_scores((feature.area,feature.shape[1],feature.shape[0]),model.limits,
                signal,model.minimum_signal,feature.active_peaks,feature.flags[0],
                profile.edge_penalty,profile.thumb_biases)
        scores,path=tree_scores(scores,primary_flag=len(feature.peaks),kind=feature.active_peaks,
            penalties=profile.penalties,mode=palm_active,bounds=blob.bounds,count=blob.count,
            signal=signal,small_limits=profile.small_limits,small_scores=profile.small_scores,
            corner=feature.flags[2],edge=feature.flags[1],thumb=thumb,
            virtual_inside=inside_virtual_area(feature.position,virtual_region),
            categories=(feature.topography[1][0],feature.topography[2][0]))
        classified.append(ClassifiedBlob(index,tuple(scores),tuple(path)))
    return ClassificationBatch(tuple(classified),tuple(rows),bool(classified))
