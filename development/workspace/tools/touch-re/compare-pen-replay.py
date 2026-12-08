#!/usr/bin/env python3
"""Conservative paired-capture comparison; no spatial fit or calibration changes.

Anchors require a unique equal nonzero pressure within a time window in BOTH
directions. Ambiguous/repeated-pressure samples are excluded. This is a subset
diagnostic, not an accuracy score or proof of full sequence equivalence.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import statistics
import struct


def android_samples(records):
    slots, current, dirty = None, None, set()
    for record in records:
        if record['kind'] == 'metadata':
            count = len(record['slots']['57'])
            slots = [{int(k): v[i] for k, v in record['slots'].items()} for i in range(count)]
            current = record['abs']['47'][0]
        elif record['kind'] == 'event':
            if slots is None:
                raise ValueError('Events precede initial slot state')
            typ, code, value = record['type'], record['code'], record['value']
            if typ == 0 and code == 3:
                raise ValueError('SYN_DROPPED invalidates state reconstruction')
            if typ == 3:
                if code == 47:
                    if not 0 <= value < len(slots):
                        raise ValueError('Invalid slot')
                    current = value
                else:
                    slots[current][code] = value
                    dirty.add(current)
            if typ == 0 and code == 0:
                for index in sorted(dirty):
                    slot = slots[index]
                    if slot.get(57, -1) >= 0 and slot.get(55) in (1, 15):
                        yield {'time': record['kernel_mono_ns'], 'x': slot[53], 'y': slot[54],
                               'pressure': slot.get(58, 0), 'tool': slot[55]}
                dirty.clear()


def replay_samples(result):
    for frame in result['frames']:
        for window in frame['windows']:
            for data in window.get('intermediate_reports_hex', []):
                raw = bytes.fromhex(data)
                if len(raw) != 32:
                    raise ValueError('Unexpected pen record size')
                flags = raw[1]
                if not flags & 1:
                    continue
                x, y, pressure = struct.unpack_from('<iiH', raw, 4)
                eraser = bool(flags & 8)
                contact = bool(flags & (16 if eraser else 2))
                yield {'time': frame['timestamp_ns'], 'x': x, 'y': y,
                       'pressure': pressure if contact else 0,
                       'tool': 15 if eraser else 1}


def replay_button_edges(result, initial=0):
    """Source-flag transitions only; initial released state is an assumption."""
    previous = initial
    for frame in result['frames']:
        for window in frame['windows']:
            for data in window.get('intermediate_reports_hex', []):
                raw = bytes.fromhex(data)
                if len(raw) != 32:
                    raise ValueError('Unexpected pen record size')
                pressed = int(bool(raw[1] & 4))
                if pressed != previous:
                    yield frame['timestamp_ns'], pressed
                    previous = pressed


def button_comparison(result, records):
    actual = list(replay_button_edges(result))
    expected = []
    for record in records:
        if record['kind'] != 'event':
            continue
        if record['type'] == 0 and record['code'] == 3:
            raise ValueError('SYN_DROPPED invalidates button comparison')
        if record['type'] == 1 and record['code'] == 331:
            if record['value'] not in (0, 1):
                raise ValueError('Unmodeled stylus key repeat/value')
            expected.append((record['kernel_mono_ns'], record['value']))
    comparable = bool(expected) and [v for _, v in actual] == [v for _, v in expected]
    return {'replay_edges': len(actual), 'android_edges': len(expected),
            'ordered_values_match': comparable,
            'dt_ms': distribution([(a[0] - b[0]) / 1000000 for a, b in zip(actual, expected)])
                     if comparable else None,
            'limitation': 'assumes initially released; ordered comparison, not proof of causality'}


def unique_anchors(replay, android, tolerance_ns):
    indices = []
    for samples in (replay, android):
        index = defaultdict(list)
        for i, sample in enumerate(samples):
            if sample['pressure'] > 0:
                index[(sample['pressure'], sample['tool'])].append((sample['time'], i))
        for entries in index.values():
            entries.sort()
        indices.append(index)

    def candidates(index, sample):
        entries = index.get((sample['pressure'], sample['tool']), [])
        start = bisect_left(entries, (sample['time'] - tolerance_ns, -1))
        end = bisect_right(entries, (sample['time'] + tolerance_ns, float('inf')))
        return entries[start:end]

    for i, sample in enumerate(replay):
        if sample['pressure'] <= 0:
            continue
        possible = candidates(indices[1], sample)
        if len(possible) != 1:
            continue
        j = possible[0][1]
        reverse = candidates(indices[0], android[j])
        if len(reverse) == 1 and reverse[0][1] == i:
            yield i, j


def distribution(values):
    if not values:
        return None
    ordered = sorted(values)
    return {'min': ordered[0], 'median': statistics.median(ordered),
            'p95': ordered[int((len(ordered) - 1) * .95)], 'max': ordered[-1]}


def projected_sequence_comparison(replay, android):
    """Diagnostic only: remove consecutive equal replay XY/pressure/tool tuples.

    This is not an evdev emulator: tracking IDs, lift boundaries, tilt and other
    fields are omitted. Equal counts are necessary, not sufficient for pairing.
    No sample deletion/alignment search based on Android values is performed.
    """
    fields = ('x', 'y', 'pressure', 'tool')
    changed, previous = [], None
    for sample in replay:
        value = tuple(sample[key] for key in fields)
        if value != previous:
            changed.append(sample)
        previous = value
    result = {'replay_projected_changes': len(changed), 'android_samples': len(android),
              'same_count': len(changed) == len(android),
              'limitation': 'projection ignores lift/tracking IDs/tilt; ordered pairing is diagnostic, not sample identity'}
    if not changed or len(changed) != len(android):
        return result
    pairs = list(zip(changed, android))
    result.update(
        exact_tuples=sum(all(a[k] == b[k] for k in fields) for a, b in pairs),
        equal_fields={k: sum(a[k] == b[k] for a, b in pairs) for k in fields},
        dx=distribution([a['x'] - b['x'] for a, b in pairs]),
        dy=distribution([a['y'] - b['y'] for a, b in pairs]),
        dt_ms=distribution([(a['time'] - b['time']) / 1000000 for a, b in pairs]))
    return result


def symmetric_projection_comparison(replay, android):
    """Apply the same fixed duplicate-removal rule independently to both streams.

    Never search for matching subsequences or trim based on coordinate values.
    Excludes tilt, tracking/lift boundaries and other event semantics.
    """
    fields = ('x', 'y', 'pressure', 'tool')

    def collapse(rows):
        result, previous = [], None
        for sample in rows:
            value = tuple(sample[key] for key in fields)
            if value != previous:
                result.append((value, sample['time']))
            previous = value
        return result

    left, right = collapse(replay), collapse(android)
    first = next((i for i, (a, b) in enumerate(zip(left, right)) if a[0] != b[0]), None)
    common = min(len(left), len(right))
    return dict(replay_changes=len(left), android_changes=len(right),
                compared_prefix_length=common, first_mismatch_index=first,
                shared_prefix_exact=first is None,
                replay_tail_timestamps=[row[1] for row in left[common:]],
                android_tail_timestamps=[row[1] for row in right[common:]],
                limitation='fixed symmetric projection, not full evdev or lifecycle equivalence')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('replay', type=Path)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--window-ms', type=int, default=50)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    if not 1 <= args.window_ms <= 500:
        ap.error('window must be 1..500ms')
    result = json.loads(args.replay.read_text())
    if result['failure'] or result['stop_reason'] != 'end_of_capture':
        ap.error('comparison requires a complete successful replay')
    data = args.capture.read_bytes()
    if hashlib.sha256(data).hexdigest() != result['capture_sha256']:
        ap.error('capture/replay hash mismatch')
    expected = list(android_samples(json.loads(line) for line in data.splitlines()))
    actual = list(replay_samples(result))
    pairs = []
    for i, j in unique_anchors(actual, expected, args.window_ms * 1000000):
        a, b = actual[i], expected[j]
        pairs.append({'replay_index': i, 'android_index': j,
                      'android_x': b['x'], 'android_y': b['y'],
                      'dx': a['x'] - b['x'], 'dy': a['y'] - b['y'],
                      'dt_ms': (a['time'] - b['time']) / 1000000})
    summary = {'replay_samples': len(actual), 'android_samples': len(expected), 'unique_pressure_anchors': len(pairs),
               'exact_xy_anchors': sum(p['dx'] == 0 and p['dy'] == 0 for p in pairs),
               'within_one_unit_xy_anchors': sum(abs(p['dx']) <= 1 and abs(p['dy']) <= 1 for p in pairs),
               'dx': distribution([p['dx'] for p in pairs]), 'dy': distribution([p['dy'] for p in pairs]),
               'dt_ms': distribution([p['dt_ms'] for p in pairs])}
    output = {'method': 'bidirectionally unique nonzero pressure/time anchors; no coordinate fit',
              'window_ms': args.window_ms, 'summary': summary, 'anchors': pairs,
              'side_button': button_comparison(result, (json.loads(line) for line in data.splitlines())),
              'projected_sequence': projected_sequence_comparison(actual, expected),
              'symmetric_projection': symmetric_projection_comparison(actual, expected),
              'limitations': ['excludes hover and ambiguous pressure values',
                              'equal pressure does not prove identical underlying sample',
                              'HID read timestamps are not per-interpolated-output timestamps']}
    with args.output.open('x') as stream:
        json.dump(output, stream, indent=2)
        stream.write('\n')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
