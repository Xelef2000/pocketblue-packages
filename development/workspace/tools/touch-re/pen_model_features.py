"""Independent tip/ring feature construction; no learned model weights."""
import math


def divide(a, b):
    if b == 0:
        if a == 0 or math.isnan(a):
            return float('nan')
        return math.copysign(float('inf'), a * math.copysign(1., b))
    return a / b


def directional_moment(values):
    a, b, c, d, e = values
    total = ((((a + 0.) + b) + c) + d) + e
    negative = a * -2.
    zero = c * 0.
    doubled = e + e
    first = (d + (((negative + 0.) - b) + zero)) + doubled
    second = (d + ((b + (0. - (negative + negative))) + zero * 0.)) + (doubled + doubled)
    variance = divide(second, total)
    root = math.sqrt(variance) if variance >= 0 else float('nan')
    return divide(divide(first, total), root)


def model_features(tip, ring, shift, coarse, ring_position, reference_index,
                   antenna, antenna_offset, auxiliary):
    """Return only the feature slots this stage owns; other slots are preserved."""
    if len(tip) != 5 or len(ring) != 9 or type(shift) is not int or not -2 <= shift <= 2:
        raise ValueError('Unverified amplitude layout or ring shift')
    centre = shift + 4
    return model_features_samples(tip,ring[centre-1:centre+2],ring[centre-2:centre+3],
        coarse,ring_position,reference_index,antenna,antenna_offset,auxiliary)


def model_features_samples(tip, slope, moment, coarse, ring_position,
                           reference_index, antenna, antenna_offset, auxiliary):
    """Explicit native-selected windows, including spans across array boundaries.

    The caller owns selection and validates storage; this routine never indexes
    outside the supplied three/five-sample windows.
    """
    if len(tip)!=5 or len(slope)!=3 or len(moment)!=5:
        raise ValueError('Expected explicit five/three/five sample windows')
    if any(not math.isnan(v) and (not math.isfinite(v) or abs(v)>1e6) for v in (*tip,*slope,*moment)):
        raise ValueError('Unbounded amplitudes')
    if any(not math.isfinite(v) or abs(v)>1e6 for v in (coarse,ring_position,auxiliary)):
        raise ValueError('Unbounded feature input')
    if any(type(v) is not int or not -128<=v<=127 for v in (reference_index,antenna)):
        raise ValueError('Expected signed byte')
    if type(antenna_offset) is not int or not 0<=antenna_offset<=255:
        raise ValueError('Expected unsigned byte')
    left=slope[1]-slope[0]
    right=slope[2]-slope[1]
    angle = (ring_position - reference_index) * math.tau
    return {0: coarse, 2: directional_moment(tip), 3: 0.,
            6: float(antenna + antenna_offset - 4), 7: ring_position,
            8: (left * left + right * right) * .5,
            9: directional_moment(moment), 10: 0.,
            11: math.sin(angle), 12: math.cos(angle), 13: auxiliary}
