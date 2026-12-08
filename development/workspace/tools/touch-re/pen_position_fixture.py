"""Explicit partial pre-capture position-state experiment, never full restore."""
import hashlib
import math
import struct


def seed_position(runtime, manager, snapshot, library_hash, group='all'):
    # warm_history is an explicit prospective-snapshot experiment: tip history,
    # previous/current position, entry byte and ring recovery only. It does not
    # restore parameters, pointers, interpolation state or a complete process.
    if group not in ('all', 'parameters', 'history', 'positions', 'entry', 'estimator', 'edge_features', 'ring_history', 'warm_history'):
        raise ValueError('Unknown partial position seed group')
    if snapshot.get('library_sha256') != library_hash:
        raise ValueError('Position snapshot library mismatch')
    config = runtime.symbol('PS_CFG_DATA_Zeta')
    if hashlib.sha256(bytes(runtime.uc.mem_read(config, 41088))).hexdigest() != snapshot.get('config_sha256'):
        raise ValueError('Position snapshot configuration mismatch')
    state = snapshot['tip_offset_state']
    obj = manager + 0x1ce8
    if state['position_elf_address'] != obj:
        raise ValueError('Position object layout mismatch')
    fields = {}
    for name, fmt in (('history', '<5dI'), ('positions', '<4d'),
                      ('entry_field', '<B'), ('vendor_index', '<I')):
        data = bytes.fromhex(state[name + '_hex'])
        values = struct.unpack(fmt, data)
        if any(isinstance(v, float) and (not math.isfinite(v) or abs(v) > 1e6) for v in values):
            raise ValueError('Unbounded position snapshot values')
        fields[name] = data
    vendor = struct.unpack('<I', fields['vendor_index'])[0]
    if vendor > 63:
        raise ValueError('Unverified position vendor selector')
    expected = runtime.read(obj, '<Q')[0] + vendor * 300 + 4 - config
    if state['coefficient_config_offset'] != expected:
        raise ValueError('Position coefficient selection mismatch')
    estimator = {}
    if group in ('estimator', 'ring_history', 'warm_history'):
        from pen_estimator_fixture import validate_estimator_state
        estimator = validate_estimator_state(state)
        if group in ('ring_history', 'warm_history'):
            estimator = {0x30: estimator[0x30]}
    if group == 'edge_features':
        from pen_edge_feature_fixture import validate_edge_feature_state
        estimator = validate_edge_feature_state(state)
    # All validation precedes mutation. Never transplant Android pointers.
    if group in ('all', 'parameters'):
        runtime.call(0x663d00, obj, vendor)
        runtime.uc.mem_write(obj + 8, fields['vendor_index'])
    for name, offset, selected in (('history', 0xb30, 'history'),
                                   ('positions', 0x9e0, 'positions'),
                                   ('entry_field', 0x93c, 'entry')):
        if group in ('all', selected, 'warm_history'):
            runtime.uc.mem_write(obj + offset, fields[name])
    for offset, data in estimator.items():
        runtime.uc.mem_write(obj + offset, data)
    return {'group': group, 'scope': 'partial position state only; not full runtime restoration'}
