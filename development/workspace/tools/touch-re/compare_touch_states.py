"""Compare complete active-contact sets at sync boundaries, without ID matching.

Sort coordinates (or geometry) within each frame, then remove identical adjacent
states. This ignores ordering/identity and timing; it is not lifecycle parity.
Unlike dirty-slot flattening, unchanged fingers remain present in each state.
"""
import argparse
import hashlib
import json
from pathlib import Path
from compare_touch_replay import replay_samples


def android_states(records, fields):
    slots = None
    current = None
    previous = None
    for row in records:
        if row['kind'] == 'metadata':
            if slots is not None:
                raise ValueError('Duplicate metadata')
            slots = [{int(k): values[i] for k, values in row['slots'].items()}
                     for i in range(len(row['slots']['57']))]
            current = row['abs']['47'][0]
            time = row['mono_ns']
        elif row['kind'] == 'event':
            if slots is None:
                raise ValueError('Missing metadata')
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
            if (typ, code) != (0, 0):
                continue
            time = row['kernel_mono_ns']
        else:
            continue
        keys = dict(x=53, y=54, major=48, minor=49, angle=52)
        values = [tuple(s.get(keys[f]) for f in fields) for s in slots
                  if s.get(57, -1) >= 0 and s.get(55, 0) == 0]
        if any(None in v for v in values):
            raise ValueError('Missing initial geometry; cannot compare full states')
        state = tuple(sorted(values))
        if state != previous:
            yield time, state
            previous = state


def replay_states(data, fields):
    active = {}
    previous = ()
    yield 0, previous  # cold replay starts empty, unlike possibly inherited Android state
    for frame in data['frames']:
        for batch in frame['batches']:
            for contact in batch:
                cid = contact['id']
                if cid == 254:
                    continue
                if contact['state'] != 7:
                    active.pop(cid, None)
                else:
                    one = dict(frames=[dict(timestamp_ns=frame['timestamp_ns'], batches=[[contact]])])
                    active[cid] = next(replay_samples(one))
            state = tuple(sorted(tuple(s[f] for f in fields) for s in active.values()))
            if state != previous:
                yield frame['timestamp_ns'], state
                previous = state


def compare_states(data, records, fields):
    left, right = list(replay_states(data, fields)), list(android_states(records, fields))
    first = next((i for i, (a, b) in enumerate(zip(left, right)) if a[1] != b[1]), None)
    return dict(fields=fields, replay_changes=len(left), android_changes=len(right),
                equal=len(left) == len(right) and first is None,
                first_mismatch_index=first,
                first_mismatch=None if first is None else dict(replay=left[first], android=right[first]),
                limitation='Unordered complete-contact states; excludes identity and timing')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('replay', type=Path)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    data = json.loads(args.replay.read_text())
    digest = hashlib.sha256(args.capture.read_bytes()).hexdigest()
    if digest != data['capture_sha256']:
        ap.error('Capture hash mismatch')
    with args.capture.open() as source:
        records = [json.loads(line) for line in source]
    result = dict(capture_sha256=digest,
                  replay_sha256=hashlib.sha256(args.replay.read_bytes()).hexdigest(),
                  xy=compare_states(data, records, ('x', 'y')),
                  geometry=compare_states(data, records, ('x', 'y', 'major', 'minor', 'angle')))
    with args.output.open('x') as target:
        json.dump(result, target, indent=2)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
