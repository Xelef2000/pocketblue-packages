#!/usr/bin/env python3
"""Fixed ordered finger-output projection; no spatial fit or nearest-point pairing.

Excludes tracking identities and lift timing. Divergence does not by itself
identify a bad algorithm: host topology/state can also differ from replay.
"""
import argparse
import hashlib
import json
from pathlib import Path
from audit_touch_contacts import audit


def android_samples(records):
    slots, current, dirty = None, None, set()
    for row in records:
        if row['kind'] == 'metadata':
            count = len(row['slots']['57'])
            slots = [{int(k): values[i] for k, values in row['slots'].items()} for i in range(count)]
            current = row['abs']['47'][0]
        elif row['kind'] == 'event':
            if slots is None:
                raise ValueError('Missing initial slot state')
            typ, code, value = row['type'], row['code'], row['value']
            if typ == 0 and code == 3:
                raise ValueError('SYN_DROPPED')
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
                    s = slots[index]
                    if s.get(57, -1) >= 0 and s.get(55, 0) == 0:
                        yield dict(time=row['kernel_mono_ns'], x=s[53], y=s[54],
                                   major=s.get(48), minor=s.get(49), angle=s.get(52))
                dirty.clear()


def replay_samples(replay):
    for frame in replay['frames']:
        for batch in frame['batches']:
            for c in batch:
                if c['id'] == 0xfe or c['state'] != 7:
                    continue
                angle = c['angle_degrees']
                yield dict(time=frame['timestamp_ns'], x=c['x'], y=c['y'],
                           major=max(c['size_x'], c['size_y']),
                           minor=min(c['size_x'], c['size_y']),
                           angle=angle-180 if angle > 90 else angle)


def project(samples, fields):
    output = []
    previous = None
    for sample in samples:
        value = tuple(sample[key] for key in fields)
        if value != previous:
            output.append((sample['time'], value))
            previous = value
    return output


def compare(replay, android, fields):
    left, right = project(replay, fields), project(android, fields)
    first = next((i for i, (a, b) in enumerate(zip(left, right)) if a[1] != b[1]), None)
    return dict(fields=fields, replay_changes=len(left), android_changes=len(right),
                shared_prefix_exact=first is None, same_count=len(left) == len(right),
                first_mismatch_index=first,
                first_mismatch=None if first is None else dict(replay=left[first], android=right[first]))


def single_contact_comparison(replay, android, lifetimes, origin, margin_ns=20_000_000):
    """Fixed time windows, clipped at inter-span midpoints to prevent reuse.

    Never optimize a shift, search spatially, or align unequal-length sequences.
    Android lifetimes select the subset; this is not whole-capture equivalence.
    """
    spans = lifetimes['contact_spans']
    results = []
    for i, span in enumerate(spans):
        if span['inherited'] or span['max_contacts'] != 1 or not span['complete']:
            continue
        lo = span['start_ns']-margin_ns
        hi = span['end_ns']+margin_ns
        if i:
            lo = max(lo, (spans[i-1]['end_ns']+span['start_ns'])//2)
        if i+1 < len(spans):
            hi = min(hi, (span['end_ns']+spans[i+1]['start_ns'])//2)
        a = project([s for s in replay if origin+lo <= s['time'] < origin+hi], ('x', 'y'))
        b = project([s for s in android if origin+lo <= s['time'] < origin+hi], ('x', 'y'))
        equal = len(a) == len(b)
        differences = [dict(index=j, dx=x[1][0]-y[1][0], dy=x[1][1]-y[1][1])
                       for j, (x, y) in enumerate(zip(a, b)) if x[1] != y[1]] if equal else None
        results.append(dict(start_ns=span['start_ns'], end_ns=span['end_ns'],
                            window_start_ns=lo, window_end_ns=hi, replay_changes=len(a),
                            android_changes=len(b), same_count=equal, differences=differences))
    return dict(margin_ns=margin_ns, spans=results,
                limitation='Fresh single-finger subset selected by Android lifetimes; not all state resets or lifecycle parity')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('replay', type=Path)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    data = json.loads(args.replay.read_text())
    digest = hashlib.sha256(args.capture.read_bytes()).hexdigest()
    if data['capture_sha256'] != digest:
        ap.error('Capture hash does not match replay')
    with args.capture.open() as source:
        records = [json.loads(line) for line in source]
    actual = list(android_samples(records))
    replay = list(replay_samples(data))
    result = dict(capture_sha256=digest, replay_samples=len(replay), android_samples=len(actual),
                  xy=compare(replay, actual, ('x', 'y')),
                  geometry=compare(replay, actual, ('x', 'y', 'major', 'minor', 'angle')),
                  single_contact=single_contact_comparison(replay, actual, audit(records), records[0]['mono_ns']),
                  limitations=['Fixed projection excludes identities, lifetimes and duplicate samples',
                               'Multi-contact ordering can differ; not an accuracy score',
                               'Replay uses synthetic topology and no live touch state seed'])
    with args.output.open('x') as target:
        json.dump(result, target, indent=2)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
