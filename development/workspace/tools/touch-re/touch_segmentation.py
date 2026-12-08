"""Standalone initial segmentation, parameterized by a caller-owned profile."""
from dataclasses import dataclass
from touch_components import ComponentScan
from touch_ccl_policy import select_threshold, error_policy
from touch_geometry import f32


@dataclass(frozen=True)
class SegmentationProfile:
    levels: tuple
    lower: float
    upper: float
    signals: tuple
    junction_threshold: float
    eligibility_threshold: float
    pixel_limit: int
    encoding_offset: float
    encoding_step: float
    moment_step: float
    moment_floor: float
    vectors: tuple
    blob_limit: int
    pair_capacity: int


@dataclass(frozen=True)
class SegmentationResult:
    status: int
    boundary_error: int | None
    irregular: bool
    scan: ComponentScan


def segment_heat(heat, *, width, height, noise, profile):
    """Segment a padded, 288-byte-stride plane; keep scan failures explicit.

    Returns component labels/moments and eligibility, not tracked contacts.
    The caller must retain padding needed by neighbor reads. No device tuning
    values, profile selection, alignment or output routing are embedded here.
    """
    if not 0 < width <= 288 or not 0 < height < 288:
        raise ValueError('Invalid segmentation dimensions')
    if len(heat) < (height+1)*288 or len(heat) % 288:
        raise ValueError('A complete padding row is required')
    if not profile.levels or len(profile.levels) > 255:
        raise ValueError('Expected bounded noise threshold levels')
    levels = tuple((f32(value), limit) for value, limit in profile.levels)
    baseline = select_threshold(noise, levels, f32(profile.lower), f32(profile.upper))
    scan = ComponentScan(heat=heat, heat_stride=288, parent_labels=bytes(len(heat)),
        parent_roots=bytes(256), label_width=288, label_height=height+1,
        origin=(0,0), bounds=(0,0,width-1,height-1), target=0, baseline=baseline,
        signal_table=profile.signals, threshold=profile.junction_threshold,
        encoding_offset=profile.encoding_offset, encoding_step=profile.encoding_step,
        moment_step=profile.moment_step, moment_floor=profile.moment_floor,
        diagonals=True, vectors=profile.vectors, max_blobs=profile.blob_limit,
        pair_capacity=profile.pair_capacity)
    status = scan.run()
    pixels = 0
    if status == 0:
        scan.finalize(signal_threshold=profile.eligibility_threshold)
        pixels = scan.visited
    error, failed = error_policy(pixels, profile.pixel_limit, scan.last_index, profile.blob_limit)
    if failed:
        status = 0xffffffff
    return SegmentationResult(status, error, error is not None, scan)
