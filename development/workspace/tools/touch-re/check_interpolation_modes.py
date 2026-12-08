"""Private live-state transition audit, not end-to-end replay validation.

Use observed entry state as input to the independent transition function.
Compare mode fields at the subsequent same-object/same-counter offset entry.
The trace entry timestamp approximates the internal clock call; timer values
are not claimed bit-exact. No coordinate values select pairs.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct

from compare_pen_stages import parse_position_line
from pen_interpolation_state import InterpolationState


def audit(rows):
    pending, counts, differences = {}, Counter(), []
    for row in rows:
        stage, obj = row['stage'], row['object']
        if stage == 'interpolation_mode':
            counts['entries'] += 1
            if obj in pending:
                counts['superseded'] += 1
            state = InterpolationState(row['mode'], row['previous_mode'], row['stamp'])
            state.update(
                valid=bool(row['valid']),
                pair=struct.unpack('<hh', struct.pack('<I', row['pair_bits'])),
                category=row['category'], report_state=row['report_state'],
                prior_category=row['prior_category'], noisy_mode=row['noisy_mode'],
                report_mode=row['report_mode'], hold=bool(row['hold']),
                clock=lambda: row['timestamp_ns'])
            pending[obj] = row, state
        elif stage == 'interpolation_offset' and obj in pending:
            entry, state = pending[obj]
            if entry['counter'] != row['counter']:
                continue  # Buffered/interpolated report, not the source report.
            del pending[obj]
            if not 0 <= row['timestamp_ns'] - entry['timestamp_ns'] <= 50_000_000:
                counts['outside_time_bound'] += 1
                continue
            counts['matched'] += 1
            expected = (state.previous_mode, state.mode)
            actual = (row['previous_mode'], row['mode'])
            if expected == actual:
                counts['modes_exact'] += 1
            else:
                differences.append(dict(timestamp_ns=entry['timestamp_ns'],
                                        counter=entry['counter'],
                                        expected=expected, actual=actual))
    counts['pending_at_end'] = len(pending)
    return dict(counts=dict(counts), differences=differences,
                scope='observed-state mode transition audit, not full replay or clock parity')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace_directory', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    stats = (args.trace_directory / 'buffer-statistics.txt').read_text()
    losses = re.findall(r'^(?:overrun|commit overrun|dropped events): (\d+)$', stats, re.M)
    if not losses or any(int(n) for n in losses):
        raise ValueError('Missing buffer statistics or trace loss')
    for name in ('boot-id', 'service-pid'):
        if ((args.trace_directory / (name + '-before.txt')).read_text() !=
                (args.trace_directory / (name + '-after.txt')).read_text()):
            raise ValueError(name + ' changed')
    rows = [row for line in (args.trace_directory / 'stages.txt').read_text().splitlines()
            if (row := parse_position_line(line)) is not None
            and row['stage'].startswith('interpolation_')]
    result = audit(rows)
    if not result['counts'].get('matched'):
        raise ValueError('No matched interpolation transitions')
    with args.output.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
    print(json.dumps(result['counts']))
