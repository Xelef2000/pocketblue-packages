"""Pointer-free extended edge-feature cache for prospective private replay."""
import struct

# CreateLsLogicAuxiliaryData copies position+0x2d0 to auxiliary+0x9a0.
# Extended predictor features occupy auxiliary+0xca0 and +0xd28.
FIELDS = {'edge_features_x': (0x5d0, '<17Q'), 'edge_features_y': (0x658, '<17Q')}


def validate_edge_feature_state(state):
    if state.get('edge_feature_state_version') != 1:
        raise ValueError('Missing or unsupported edge feature snapshot')
    result = {}
    for name, (offset, fmt) in FIELDS.items():
        raw = bytes.fromhex(state[name + '_hex'])
        if len(raw) != struct.calcsize(fmt):
            raise ValueError('Invalid edge feature cache length')
        # Preserve raw arithmetic bits, including NaNs; no pointers or counters.
        result[offset] = raw
    return result
