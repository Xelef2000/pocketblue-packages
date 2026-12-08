#!/usr/bin/env python3
"""Read narrowly scoped configuration from the rooted stock Android service.

No ptrace, stopping, injection, settings writes or device files are used.
Private output includes configuration and address information. Never publish it.
Reads are not an atomic process snapshot; repeated equality is only a check.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

LIBRARY = '/vendor/lib64/c1/libsurfacetouch_c1.so'
SHA256 = 'bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17'
SERVICE = 'vendor.surface.touchpen@1.3-service'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--serial', required=True)
    ap.add_argument('--output', required=True, type=Path)
    ap.add_argument('--include-pen-history', action='store_true',
                    help='Also read the private recent-pen database and vendor selection')
    ap.add_argument('--include-tip-offset-state', action='store_true',
                    help='Read narrow tip-correction history for a prospective replay experiment')
    ap.add_argument('--include-estimator-state', action='store_true',
                    help='Also read a versioned pointer-free estimator subset; requires tip-offset state')
    ap.add_argument('--include-edge-feature-state', action='store_true',
                    help='Read retained edge features; requires tip-offset state')
    args = ap.parse_args()
    if args.include_estimator_state and not args.include_tip_offset_state:
        ap.error('estimator state requires --include-tip-offset-state')
    if args.include_edge_feature_state and not args.include_tip_offset_state:
        ap.error('edge feature state requires --include-tip-offset-state')
    if args.output.exists():
        ap.error('output exists')

    def remote(command):
        result = subprocess.run(['adb', '-s', args.serial, 'exec-out', 'su', '-c', command],
                                check=True, capture_output=True, timeout=30)
        if result.stderr:
            raise RuntimeError(result.stderr.decode(errors='replace'))
        return result.stdout

    if remote(f'sha256sum {LIBRARY}').decode().split()[0] != SHA256:
        raise RuntimeError('Unsupported live middleware hash')
    pid = remote(f'pidof {SERVICE}').decode().strip()
    if not pid.isdigit():
        raise RuntimeError('Expected one service PID')
    maps = remote(f'cat /proc/{pid}/maps').decode().splitlines()
    candidates = [line for line in maps if line.split()[-1] == LIBRARY and line.split()[2] == '00000000']
    if len(candidates) != 1:
        raise RuntimeError('Cannot establish middleware load base')
    base = int(candidates[0].split('-')[0], 16)

    def read(address, size):
        if not 0 < size <= 41088:
            raise ValueError('Out-of-scope read size')
        result = remote(f'dd if=/proc/{pid}/mem bs=1 skip={address} count={size} status=none')
        if len(result) != size:
            raise RuntimeError('Short process-memory read')
        return result

    pointer = read(base + 0xd1a200, 8)
    config_address = struct.unpack('<Q', pointer)[0]
    # This probe deliberately supports only the verified stored Zeta object.
    if config_address != base + 0xc59d94:
        raise RuntimeError('Live configuration is not the expected Zeta block')
    config = read(config_address, 41088)
    alignment_pointer = read(base + 0xd1d630 + 0x34e8, 8)
    alignment_address = struct.unpack('<Q', alignment_pointer)[0]
    if not alignment_address:
        raise RuntimeError('Pen alignment pointer is null')
    alignment = read(alignment_address, 8)
    # Symbol-sized algorithm controls, not unrelated process memory. These may
    # change independently of the main configuration block during initialization.
    controls = {
        # Manager + HastaPostProcessing + ZeroForceInkingPostProcess.
        # Scalar averaging state only; no list pointers or allocations.
        'pen_voltage_average_state': (0xd1d630 + 0x530 + 0xcb8 + 0x5c, 28),
        'pen_history_z_ratio_per_gain': (0xd2ed78 + 0x148, 24),
        'position_iir_override': (0xd2ecbc, 16),
        'position_offset_override': (0xd2ecb0, 12),
        'jitter_counter_limit': (0xd2eccc, 4),
        'edge_model_enabled': (0xd198b9, 1),
        'near_edge_model_enabled': (0xd198b8, 1),
        'edge_thresholds': (0xd2ed30, 32),
        'speed_history_count': (0xd2ed10, 8),
        'speed_inverse_scale': (0xd2ed18, 4),
        'speed_history_weights_vector': (0xd2ecf8, 24),
        'speed_noise_factor_a': (0xd1988c, 4),
        'speed_noise_factor_b': (0xd19890, 4),
        'speed_points_count': (0xd19898, 8),
        'speed_min_time': (0xd198a0, 4),
        'speed_max_time': (0xd198a4, 4),
        'speed_noise_threshold': (0xd198a8, 4),
        'speed_min_valid_threshold': (0xd198ac, 4),
        'speed_hysteresis': (0xd198b0, 4),
        'speed_max_before_quantization': (0xd198b4, 4),
    }
    control_data = {name: read(base + offset, size) for name, (offset, size) in controls.items()}
    weights_vector = control_data['speed_history_weights_vector']
    weights_begin, weights_end, weights_capacity = struct.unpack('<QQQ', weights_vector)
    # Android heap pointers can carry a top-byte tag. /proc/pid/mem offsets
    # must use the mapped virtual address, not the tagged userspace pointer.
    weights_begin, weights_end, weights_capacity = (
        value & 0x00ffffffffffffff for value in (weights_begin, weights_end, weights_capacity))
    if not 0 < weights_begin <= weights_end <= weights_capacity or (weights_end - weights_begin) % 4 or weights_end - weights_begin > 256:
        raise RuntimeError('Unexpected speed-history weights vector bounds')
    if not any('r' in fields[1] and
               int(fields[0].split('-')[0], 16) <= weights_begin < weights_end <= int(fields[0].split('-')[1], 16)
               for fields in (line.split() for line in maps)):
        raise RuntimeError('Speed-history weights are outside readable mappings')
    weights = read(weights_begin, weights_end - weights_begin)
    tip_state = None
    tip_reads = {}
    if args.include_tip_offset_state:
        # Manager embeds PenProcessing at +0x1c40, which embeds PenPosition
        # at +0xa8 (verified at the stock initialization call sites).
        position_address = base + 0xd1d630 + 0x1c40 + 0xa8
        tip_fields = {'history': (0xb30, 44), 'positions': (0x9e0, 32),
                      'entry_field': (0x93c, 1), 'vendor_index': (8, 4),
                      # PenPosition::Reset passes this embedded object to
                      # RingCorruption::Reset; 2 doubles, 2 uint32s, 1 byte.
                      'ring_history': (0x30, 25),
                      'coefficient_pointer': (0x10, 8)}
        if args.include_estimator_state:
            from pen_estimator_fixture import FIELDS
            tip_fields.update({name: (offset, struct.calcsize(fmt))
                               for name, (offset, fmt) in FIELDS.items()})
        if args.include_edge_feature_state:
            from pen_edge_feature_fixture import FIELDS as EDGE_FIELDS
            tip_fields.update({name: (offset, struct.calcsize(fmt))
                               for name, (offset, fmt) in EDGE_FIELDS.items()})
        for name, (offset, size) in tip_fields.items():
            address = position_address + offset
            tip_reads[address] = read(address, size)
        raw = {name: tip_reads[position_address + offset] for name, (offset, _) in tip_fields.items()}
        coeff_pointer = struct.unpack('<Q', raw['coefficient_pointer'])[0] & 0x00ffffffffffffff
        if not config_address <= coeff_pointer <= config_address + len(config) - 0x68:
            raise RuntimeError('Tip coefficients outside verified configuration block')
        tip_state = {'scope': 'partial live tip-correction history, not a complete processing snapshot',
                     'position_elf_address': position_address - base,
                     'coefficient_config_offset': coeff_pointer - config_address,
                     **{name + '_hex': value.hex() for name, value in raw.items()
                        if name != 'coefficient_pointer'}}
        if args.include_estimator_state:
            from pen_estimator_fixture import validate_estimator_state
            tip_state['estimator_state_version'] = 1
            validate_estimator_state(tip_state)
        if args.include_edge_feature_state:
            from pen_edge_feature_fixture import validate_edge_feature_state
            tip_state['edge_feature_state_version'] = 1
            validate_edge_feature_state(tip_state)
    history = None
    if args.include_pen_history:
        # PenHistoryDb singleton contains RecentPensDb at +0x2c. Its stored
        # RecentPensStruct begins at +0x14 and is the 241-byte storage key 1.
        history_address = base + 0xd2ed78 + 0x2c
        history = read(history_address, 0x11c)
    if (read(config_address, 41088) != config or read(base + 0xd1a200, 8) != pointer
            or read(base + 0xd1d630 + 0x34e8, 8) != alignment_pointer
            or read(alignment_address, 8) != alignment
            or remote(f'pidof {SERVICE}').decode().strip() != pid):
        raise RuntimeError('Configuration changed during snapshot; discard and retry')
    for name, (offset, size) in controls.items():
        if read(base + offset, size) != control_data[name]:
            raise RuntimeError('Algorithm controls changed during snapshot')
    if read(weights_begin, len(weights)) != weights:
        raise RuntimeError('Speed-history weights changed during snapshot')
    if any(read(address, len(value)) != value for address, value in tip_reads.items()):
        raise RuntimeError('Tip-correction history changed during snapshot; retry with pen away')
    if history is not None and read(history_address, len(history)) != history:
        raise RuntimeError('Pen history changed during snapshot; discard and retry')
    result = dict(scope='read-only live configuration; not capture-time or atomic state',
                  utc=datetime.now(timezone.utc).isoformat(), library_sha256=SHA256,
                  pid=int(pid), load_base=base, config_address=config_address,
                  config_sha256=hashlib.sha256(config).hexdigest(),
                  config_base64=base64.b64encode(config).decode(),
                  algorithm_controls={name: {'elf_address': controls[name][0], 'hex': data.hex()}
                                      for name, data in control_data.items()},
                  alignment_hex=alignment.hex(), alignment_values=struct.unpack('<ff', alignment))
    result['speed_history_weights_hex'] = weights.hex()
    if tip_state is not None:
        result['tip_offset_state'] = tip_state
    if history is not None:
        from pen_history_fixture import validate_history
        stored = validate_history(history[0x14:0x14 + 241])
        result['pen_history'] = {
            'scope': 'private state at snapshot time; capture relationship must be established separately',
            'recent_db_hex': history.hex(),
            'storage_key_1_base64': base64.b64encode(stored).decode(),
            'storage_key_1_sha256': hashlib.sha256(stored).hexdigest(),
            'vendor_enum': history[0x118],
        }
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: result[key] for key in ('scope', 'config_sha256', 'alignment_values')}))


if __name__ == '__main__':
    main()
