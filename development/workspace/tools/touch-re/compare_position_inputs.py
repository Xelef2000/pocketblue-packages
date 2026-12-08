"""Private ordered stage comparison; never match using coordinate values."""
import argparse
from collections import defaultdict, Counter
import json
from pathlib import Path
from compare_pen_stages import parse_position_line

NAMES = {'PerformXgBoostPrediction': 'position_model',
         'RunXgBoostLogic': 'position_logic',
         'CombineCoarseAndFinePosition': 'position_combine', 'tip_offset': 'position_offset'}


def compare_position(live, events):
    # Combination has no counter argument: associate it with the immediately
    # preceding model call on the same position object. Reject reused/stale pairs.
    pending = {}
    groups = defaultdict(list)
    for original in live:
        row = dict(original)
        if row['stage'] in ('ring_force', 'host_lift_reset', 'position_reset',
                            'position_features_x', 'position_features_y', 'position_voltage'):
            continue  # No source counter; compare separately using logic context.
        if row['stage'] == 'position_model':
            pending[row['object']] = row
        elif row['stage'] == 'position_combine':
            model = pending.pop(row['object'], None)
            if model is None or not 0 <= row['timestamp_ns'] - model['timestamp_ns'] < 50_000_000:
                raise ValueError('Unpaired combination input')
            row['counter'] = model['counter']
        groups[row['stage'], row['counter']].append(row)
    expected = defaultdict(list)
    for event in events:
        for sample in event.get('tip_geometry', []):
            row = dict(sample, timestamp_ns=event['timestamp_ns'], stage='position_geometry')
            expected['position_geometry', row['counter']].append(row)
        counter = None
        for sample in event['stage_inputs']:
            row = dict(sample, timestamp_ns=event['timestamp_ns'])
            row['stage'] = NAMES[row['stage']]
            if row['stage'] == 'position_model':
                counter = row['counter']
            elif row['stage'] == 'position_combine':
                if counter is None:
                    raise ValueError('Replay combination lacks model call')
                row['counter'] = counter
            expected[row['stage'], row['counter']].append(row)
    counts, differences = Counter(), []
    for key, rows in expected.items():
        candidates = [row for row in groups.get(key, [])
                      if rows[0]['timestamp_ns'] - 50_000_000 <= row['timestamp_ns'] <=
                      rows[-1]['timestamp_ns'] + 50_000_000]
        stage = key[0]
        counts[stage + ':replay'] += len(rows)
        if len(candidates) != len(rows):
            counts[stage + ':unresolved'] += len(rows)
            continue
        for actual, reference in zip(candidates, rows):
            if abs(actual['timestamp_ns'] - reference['timestamp_ns']) > 50_000_000:
                counts[stage + ':unresolved'] += 1
                continue
            counts[stage + ':matched'] += 1
            changes = {field: {'live': actual[field], 'replay': value}
                       for field, value in reference.items()
                       if field not in ('stage', 'timestamp_ns') and actual[field] != value}
            if changes:
                differences.append({'stage': stage, 'counter': key[1],
                                    'timestamp_ns': reference['timestamp_ns'],
                                    'live_timestamp_ns': actual['timestamp_ns'],
                                    'differences': changes})
            else:
                counts[stage + ':exact'] += 1
    differences.sort(key=lambda row: row['timestamp_ns'])
    return {'counts': dict(counts), 'differences': differences,
            'caveat': 'Ordered same-counter calls with equal multiplicity and 50ms bound; diagnostic alignment only.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('replay', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    live = [row for line in args.trace.read_text().splitlines()
            if (row := parse_position_line(line)) is not None]
    result = compare_position(live, json.loads(args.replay.read_text())['position_trace']['events'])
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result['counts'], sort_keys=True))
