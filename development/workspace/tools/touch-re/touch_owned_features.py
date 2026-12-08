"""Feature extraction from owned components and caller-supplied tuning.

This stage does not classify or track contacts. Its context explicitly carries
palm/pen state that the surrounding pipeline must derive independently.
"""
from dataclasses import dataclass,field
from copy import deepcopy
import math
from touch_geometry import f32
from touch_feature_policy import center,feature_route,segmentation_levels
from touch_feature_moments import accumulate
from touch_border import border_flags
from touch_blob_radius import blob_radius
from touch_peak_detection import is_peak
from touch_peak_saddle import suppress_short_saddles
from touch_long_saddle import suppress_long_saddles
from touch_component_features import topography_features
from touch_halo import halo_feature
from touch_shape import shape_features


@dataclass(frozen=True)
class FeatureProfile:
    area_limit: int
    large_limit: int
    palm_large_limit: int
    margin: float
    topology: int
    seam_enabled: int
    seam: int
    pitches: tuple
    radius_gain: float
    peak_tolerance: float
    short_saddles: tuple
    long_distance: int
    long_ratio: float
    topology_offset: float
    topology_base: float
    topology_gains: tuple
    halo_scale: float
    halo_ratios: tuple
    axis_mode: int
    large_area: int
    large_topography: tuple
    large_shape: tuple
    peak_capacity: int
    topography_blob_limit: int
    topography_pair_capacity: int
    eligibility_threshold: float


@dataclass
class BlobFeatures:
    component: object
    position: tuple=(0.,0.)
    radius: float=0.
    border: int=0
    flags: tuple=(0,0,0,0)
    angle: int=0
    peaks: list=field(default_factory=list)
    active_peaks: int=0
    pen_rejected: int=0
    forced: int=0
    halo_sum: float=0.
    halo: float=0.
    shape: tuple=(0.,0.)
    topography: tuple=((0,0),(0,0),(0,0))
    area: int=0


@dataclass(frozen=True)
class FeatureBatch:
    status: int
    boundary_error: int | None
    blobs: tuple
    roots: bytes
    active_count: int
    vectors: tuple


def extract_features(scan, *, width, height, profile, palm_active=0,
                     pen_position=None, atan=math.atan):
    if not scan.finalized or scan.heat_stride!=288 or scan.origin!=(0,0) or scan.label_width!=288:
        raise ValueError('A finalized full-plane scan is required')
    blobs=[BlobFeatures(deepcopy(blob)) for blob in scan.components]
    roots=bytearray(scan.roots)
    active=scan.active_count
    vectors=tuple(tuple(v) for v in scan.vectors)
    def signal(x,y):return scan.signal_table[scan.heat[y*288+x]]
    def result(status=0,error=None):return FeatureBatch(status,error,tuple(blobs),bytes(roots),active,vectors)
    for feature in blobs:
        blob=feature.component
        if not blob.label or blob.state&254==4:continue
        feature.position=center(blob.moments[2:4],blob.moments[0])
        if pen_position is not None:
            dx,dy=(f32(a-b) for a,b in zip(feature.position,pen_position))
            distance=f32(f32(dx*dx)+f32(dy*dy))
            if distance<36.:
                feature.pen_rejected=1
                roots=bytearray(0 if value==blob.label else value for value in roots)
                blob.state,blob.label=5,0;active-=1
                continue
        strength=scan.signal_table[blob.minimum]
        route=feature_route(strength,blob.count,profile.area_limit,profile.large_limit,profile.palm_large_limit,palm_active)
        if route=='weak':
            blob.state,blob.label=5,0;active-=1
            continue
        if route=='overflow':return result(0xffffffff,-2000)
        if route=='large':
            feature.position=center(blob.moments[2:4],blob.moments[0],True)
            feature.radius=4.5;feature.area=profile.large_area
            feature.topography=profile.large_topography;feature.shape=profile.large_shape
            feature.peaks=[(0,0,0)];feature.active_peaks=1;feature.halo=2.;feature.forced=1
            continue
        feature.border,feature.flags=border_flags(blob.bounds,feature.position,(width,height),
            profile.margin,palm_active,profile.topology,profile.seam_enabled,profile.seam,(0,0,0,0))
        x0,y0,x1,y1=blob.bounds
        matrix=[scan.heat[y*288+x0:y*288+x1+1] for y in range(y0,y1+1)]
        feature.radius=blob_radius(0.,feature.border,feature.flags[3],matrix,(0,0,x1-x0,y1-y0),
            scan.signal_table,profile.pitches,profile.radius_gain)
        def visit(x,y):
            if is_peak(x,y,signal,width,height,profile.peak_tolerance) and len(feature.peaks)<profile.peak_capacity:
                feature.peaks.append((x,y,1))
        xx,yy,xy=accumulate(blob.bounds,blob.label,scan.labels,roots,scan.heat,scan.signal_table,
            blob.moments[4],blob.moments[6],blob.moments[7],visit)
        feature.peaks=suppress_short_saddles(feature.peaks,signal,dict(zip((2,4,5),profile.short_saddles)))
        feature.peaks=suppress_long_saddles(feature.peaks,signal,profile.long_distance,profile.long_ratio)
        feature.peaks=[(x,y,0 if flag==1 and signal(x,y)<=f32(.04) else flag) for x,y,flag in feature.peaks]
        feature.active_peaks=sum(flag==1 for _,_,flag in feature.peaks)
        feature.topography=((1,blob.count&255),)*3
        levels=segmentation_levels(strength,profile.topology_offset,profile.topology_base,0,blob.bounds,profile.topology_gains)
        if levels is not None:
            topology=topography_features(levels=levels,initial_features=feature.topography,vectors=vectors,
                heat=scan.heat,heat_stride=288,parent_labels=scan.labels,parent_roots=roots,bounds=blob.bounds,
                target=blob.label,signal_table=scan.signal_table,threshold=scan.threshold,
                signal_threshold=profile.eligibility_threshold,encoding_offset=scan.encoding_offset,
                encoding_step=scan.encoding_step,moment_step=scan.moment_step,moment_floor=scan.moment_floor,
                diagonals=False,max_blobs=profile.topography_blob_limit,pair_capacity=profile.topography_pair_capacity)
            feature.topography=topology.features;vectors=topology.vectors
        feature.halo_sum,feature.halo=halo_feature(blob.bounds,width,height,blob.label,
            lambda x,y:scan.labels[y*288+x],signal,strength,profile.halo_scale,scan.baseline,
            profile.halo_ratios,f32(.0001),feature.flags[0]==1)
        try:
            feature.angle,*shape=shape_features(xx,yy,xy,blob.moments[4],blob.count,profile.axis_mode,atan)
        except ValueError as exc:
            raise ValueError((str(exc),xx,yy,xy,blob.moments[4],blob.count,profile.axis_mode)) from exc
        feature.shape=tuple(shape);feature.area=blob.count
    return result()
