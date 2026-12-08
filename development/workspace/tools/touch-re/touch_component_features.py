"""Multi-threshold topography features using owned component storage."""
from dataclasses import dataclass
from touch_components import ComponentScan


@dataclass(frozen=True)
class TopographyResult:
    features: tuple
    completed_levels: int
    scan_error: int
    vectors: tuple


def topography_features(*, levels, initial_features, vectors, **scan_parameters):
    """Return per-level active counts/max cell counts and explicit scan failure.

    Native scan failure stops later levels while returning success. This API
    exposes that failure separately and preserves untouched initial features.
    The caller supplies all encoding, capacity and threshold parameters.
    """
    if len(initial_features) != len(levels):
        raise ValueError('One initial feature pair is required per level')
    parameters = dict(scan_parameters)
    signal_threshold = parameters.pop('signal_threshold')
    bounds = parameters['bounds']
    parameters.update(origin=bounds[:2], label_width=bounds[2]-bounds[0]+1,
                      label_height=bounds[3]-bounds[1]+2)
    features = list(initial_features)
    current_vectors = tuple(tuple(vector) for vector in vectors)
    for index, baseline in enumerate(levels):
        scan = ComponentScan(**parameters, baseline=baseline, vectors=current_vectors)
        error = scan.run()
        current_vectors = tuple(tuple(vector) for vector in scan.vectors)
        if error:
            return TopographyResult(tuple(features), index, error, current_vectors)
        scan.finalize(signal_threshold=signal_threshold)
        features[index] = (scan.active_count, scan.maximum_cells & 255)
    return TopographyResult(tuple(features), len(levels), 0, current_vectors)
