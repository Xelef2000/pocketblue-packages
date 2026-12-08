"""Explicit pointer-free estimator-state subset for private replay experiments.

Offsets describe the pinned build only. Never transplant Android pointers or
claim these fields are a complete processing-state snapshot.
"""
import math
import struct

FIELDS = {
    'estimator_methods': (0xe8, '<2I'),
    'estimator_antennas': (0x268, '<8B'),
    'estimator_normalizer_history': (0x270, '<12d'),
    'estimator_tip_amplitudes': (0x6e0, '<10d'),
    'estimator_ring_amplitudes': (0x730, '<18d'),
    'estimator_flags': (0xb68, '<6B'),
    'estimator_ring_history': (0x30, '<2d2IB'),
}


def validate_estimator_state(state):
    if state.get('estimator_state_version') != 1:
        raise ValueError('Missing or unsupported estimator subset')
    result = {}
    for name, (offset, fmt) in FIELDS.items():
        data = bytes.fromhex(state[name+'_hex'])
        values = struct.unpack(fmt, data)
        # NaN/Inf are legitimate saved arithmetic results; preserve their bits.
        if any(isinstance(v, float) and math.isfinite(v) and abs(v) > 1e9 for v in values):
            raise ValueError('Unbounded estimator state')
        if name == 'estimator_methods' and any(v > 10 for v in values):
            raise ValueError('Unverified estimator method')
        result[offset] = data
    return result
