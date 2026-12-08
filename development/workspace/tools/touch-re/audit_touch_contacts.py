#!/usr/bin/env python3
"""Audit Android contact lifetimes without guessing physical panel or gesture.

Uses initial slot state and SYN_REPORT boundaries; times are capture-relative.
An inherited contact is not a fresh tracker initialization reference.
"""
import argparse
import json
from pathlib import Path


def audit(records):
    slots = None
    current = origin = None
    previous_count = None
    transitions = []
    spans = []
    start = None
    inherited = False
    maximum = 0
    end = None
    initial_count = None
    sync_counts = {}
    for row in records:
        if row['kind'] == 'metadata':
            if slots is not None:
                raise ValueError('Duplicate metadata')
            slots = [{int(k): v[i] for k, v in row['slots'].items()}
                     for i in range(len(row['slots']['57']))]
            current = row['abs']['47'][0]
            origin = row['mono_ns']
            initial_count = sum(s.get(57, -1) >= 0 and s.get(55, 0) == 0 for s in slots)
            previous_count = initial_count
            if initial_count:
                start, inherited, maximum = 0, True, initial_count
        elif row['kind'] == 'event':
            if slots is None:
                raise ValueError('Missing initial state')
            typ, code, value = row['type'], row['code'], row['value']
            if typ == 0 and code == 3:
                raise ValueError('SYN_DROPPED invalidates lifetimes')
            if typ == 3:
                if code == 47:
                    if not 0 <= value < len(slots):
                        raise ValueError('Invalid slot')
                    current = value
                else:
                    slots[current][code] = value
            if typ != 0 or code != 0:
                continue
            end = row['kernel_mono_ns']-origin
            count = sum(s.get(57, -1) >= 0 and s.get(55, 0) == 0 for s in slots)
            sync_counts[count] = sync_counts.get(count, 0)+1
            if count != previous_count:
                transitions.append(dict(relative_ns=end, fingers=count))
            if count and start is None:
                start, inherited, maximum = end, False, count
            if start is not None:
                maximum = max(maximum, count)
                if not count:
                    spans.append(dict(start_ns=start, end_ns=end, inherited=inherited,
                                      max_contacts=maximum, complete=True))
                    start = None
            previous_count = count
    if slots is None:
        raise ValueError('No metadata')
    if start is not None:
        spans.append(dict(start_ns=start, end_ns=end, inherited=inherited,
                          max_contacts=maximum, complete=False))
    return dict(initial_finger_count=initial_count, sync_counts=sync_counts,
                contact_spans=spans, transitions=transitions,
                limitations=['Counts and lifetimes only, no physical-panel inference',
                             'Empty Android output does not prove all internal histories reset'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    with args.capture.open() as stream:
        result = audit(json.loads(line) for line in stream)
    with args.output.open('x') as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
