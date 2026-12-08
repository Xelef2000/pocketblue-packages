"""Compare private live uprobes with replay entries, without positional matching."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

STAGES = {'pre_filter': 'position_filter', 'pre_offset': 'offset',
          'pre_jitter': 'jitter', 'pre_interpolation': 'interpolation',
          'pre_smoothing': 'smoothing'}
LINE = re.compile(r'\s(\d+\.\d+): (pre_filter|pre_offset|pre_jitter|pre_interpolation|pre_smoothing): .*? report=(\d+) '
                  r'x=(-?\d+) y=(-?\d+) counter=(\d+) tick=(\d+) category=(\d+) '
                  r'correction_x=(-?\d+) correction_y=(-?\d+) mode=(\d+)$')
POSITION_LINE = re.compile(r'\s(\d+\.\d+): (position_model|position_combine|position_voltage|position_features_x|position_features_y|position_offset|position_logic|position_geometry|ring_force|host_lift_reset|position_reset|interpolation_mode|interpolation_offset|interpolation_triangle): '
                           r'\(0x[0-9a-f]+\) (.*)$')
POSITION_FIELDS = {
    'position_geometry': {'object', 'counter', 'previous_x_bits', 'previous_y_bits',
                          'current_x_bits', 'current_y_bits'},
    'position_voltage': {'object', 'input', 'counter', 'voltage_bits', 'reference_bits'},
    'position_features_x': {'object', 'model', 'method'} | {f'f{i}' for i in range(25)},
    'position_features_y': {'object', 'model', 'method'} | {f'f{i}' for i in range(25)},
    'host_lift_reset': {'object'},
    'position_reset': {'object', 'history_x', 'history_y', 'remaining', 'recovery', 'force'},
    'position_logic': {'object', 'input', 'counter', 'source', 'ring_available', 'aux',
                       'selector_x', 'selector_y', 'method_x', 'method_y',
                       'remaining', 'recovery', 'force'},
    'ring_force': {'object', 'remaining', 'recovery', 'force'},
    'position_model': {'object', 'input', 'counter', 'model', 'method', 'history', 'flags'},
    'position_combine': {'object', 'model', 'method', 'coarse_x', 'coarse_y', 'row3_x', 'row3_y'},
    'position_offset': {'object', 'input', 'counter', 'tilt', 'azimuth', 'valid', 'entry',
                        'previous', 'h0', 'h1', 'h2', 'h3', 'h4'},
}
INTERPOLATION_FIELDS = {
    'object', 'counter', 'tick', 'category', 'report_state', 'valid', 'pair_bits',
    'hold', 'report_mode', 'xy_bits', 'correction_bits', 'methods_bits',
    'previous_mode', 'mode', 'stamp', 'prior_category',
    'previous_correction_bits', 'retained_correction_bits', 'previous_xy_bits',
    'retained_methods_bits',
}
for _stage in ('interpolation_mode', 'interpolation_offset', 'interpolation_triangle'):
    POSITION_FIELDS[_stage] = INTERPOLATION_FIELDS | (
        {'noisy_mode'} if _stage == 'interpolation_mode' else set())


def parse_position_line(line):
    match = POSITION_LINE.search(line)
    if not match:
        return None
    stamp, stage, fields = match.groups()
    pairs = re.findall(r'(\w+)=(\d+)', fields)
    if (' '.join(f'{key}={value}' for key, value in pairs) != fields or
            len(pairs) != len(POSITION_FIELDS[stage]) or
            {key for key, _ in pairs} != POSITION_FIELDS[stage]):
        raise ValueError('Unexpected position fields')
    sec, fraction = stamp.split('.')
    return {'timestamp_ns': int(sec) * 10**9 + int(fraction.ljust(9, '0')),
            'stage': stage, **{key: int(value) for key, value in pairs}}


def parse_trace(text):
    rows = []
    for line in text.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        if parse_position_line(line) is not None:
            continue  # Separate schema; retain in raw trace for position analysis.
        match = LINE.search(line)
        if not match:
            raise ValueError('Unrecognized trace line: ' + line[:160])
        stamp, stage, *values = match.groups()
        sec, fraction = stamp.split('.')
        pointer, x, y, counter, tick, category, cx, cy, mode = map(int, values)
        rows.append({'timestamp_ns': int(sec) * 10**9 + int(fraction.ljust(9, '0')),
                     'stage': STAGES[stage], 'report': pointer, 'xy': [x, y],
                     'counter': counter, 'tick': tick, 'category': category,
                     'correction_xy': [cx, cy], 'report_mode': mode})
    return rows


def compare(live, replay, tolerance_ns=50_000_000, counter_offset=0, tick_offset=0,
            tick_tolerance=0, tick_bits=32):
    if tick_bits not in (16, 32):
        raise ValueError('Tick width must be 16 or 32')
    tick_modulus = 2**tick_bits
    if tick_tolerance not in (0, 1):
        raise ValueError('Tick tolerance must be zero or one')
    # Counter/tick/category plus stage and bounded timestamp, never XY, select
    # candidates. Ambiguity is reported rather than resolved by best coordinate.
    index = {}
    for row in live:
        if row.get('report') == 0:
            continue  # RunSmoothing(NULL) is an empty list, not a pen sample.
        key = (row['stage'], row['counter'], row['tick'] % tick_modulus, row['category'])
        index.setdefault(key, []).append(row)
    counts, differences = Counter(), []
    used = set()
    for event in replay:
        stage = event['stage']
        if stage not in STAGES.values():
            continue
        before = event['before']
        key = (stage, (before['counter'] + counter_offset) % 256,
               (before['tick'] + tick_offset) % tick_modulus, before['category'])
        candidates = [row for delta in range(-tick_tolerance, tick_tolerance + 1)
                      for row in index.get((key[0], key[1], (key[2] + delta) % tick_modulus, key[3]), [])
                      if abs(row['timestamp_ns'] - event['timestamp_ns']) <= tolerance_ns]
        counts[stage + ':replay'] += 1
        if len(candidates) != 1:
            counts[stage + (':unmatched' if not candidates else ':ambiguous')] += 1
            continue
        row = candidates[0]
        if id(row) in used:
            raise ValueError('Live row matched more than once')
        used.add(id(row))
        counts[stage + ':matched'] += 1
        changed = {field: {'live': row[field], 'replay': before[field]}
                   for field in ('xy', 'correction_xy', 'report_mode')
                   if row[field] != before[field]}
        if not changed:
            counts[stage + ':exact'] += 1
        else:
            differences.append({'stage': stage, 'timestamp_ns': event['timestamp_ns'],
                                'live_timestamp_ns': row['timestamp_ns'],
                                'counter': before['counter'], 'tick': before['tick'],
                                'category': before['category'], 'differences': changed})
    return {'counts': dict(counts), 'differences': differences,
            'live_rows': len(live), 'tolerance_ns': tolerance_ns,
            'null_report_rows': sum(row.get('report') == 0 for row in live),
            'counter_offset': counter_offset, 'tick_offset': tick_offset,
            'tick_tolerance': tick_tolerance,
            'tick_bits': tick_bits,
            'caveat': 'Unique counter/tick/category/time matches, not proof of identical lifecycle.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace_directory', type=Path)
    parser.add_argument('replay', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--counter-offset', type=int, default=0)
    parser.add_argument('--tick-offset', type=int, default=0)
    parser.add_argument('--tick-tolerance', type=int, choices=(0, 1), default=0)
    parser.add_argument('--tick-bits', type=int, choices=(16, 32), default=32)
    args = parser.parse_args()
    stats = (args.trace_directory / 'buffer-statistics.txt').read_text()
    losses = re.findall(r'^(?:overrun|commit overrun|dropped events): (\d+)$', stats, re.M)
    if not losses or any(int(value) for value in losses):
        raise ValueError('Missing buffer statistics or trace loss')
    for name in ('boot-id', 'service-pid'):
        if ((args.trace_directory / (name + '-before.txt')).read_text() !=
                (args.trace_directory / (name + '-after.txt')).read_text()):
            raise ValueError(name + ' changed')
    live = parse_trace((args.trace_directory / 'stages.txt').read_text())
    replay = json.loads(args.replay.read_text())['filter_trace']['events']
    result = compare(live, replay, counter_offset=args.counter_offset,
                     tick_offset=args.tick_offset, tick_tolerance=args.tick_tolerance,
                     tick_bits=args.tick_bits)
    with args.output.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
    print(json.dumps(result['counts'], sort_keys=True))


if __name__ == '__main__':
    main()
