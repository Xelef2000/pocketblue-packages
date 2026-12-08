"""Compare raw predictor Entry unions using source counters, never coordinates."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from compare_pen_stages import parse_position_line


def compare_features(live, events):
    pending, actual, expected = {}, defaultdict(list), defaultdict(list)
    for row in live:
        if row['stage'] == 'position_model':
            pending[row['object']] = row
        elif row['stage'] in ('position_features_x', 'position_features_y'):
            model = pending.get(row['object'])
            if (model is None or not 0 <= row['timestamp_ns'] - model['timestamp_ns'] < 50_000_000
                    or (row['model'], row['method']) != (model['model'], model['method'])):
                raise ValueError('Feature snapshot lacks matching preceding model entry')
            axis = row['stage'][-1]
            key = model['counter'], row['model'], row['method'], axis
            actual[key].append((row['timestamp_ns'], [row[f'f{i}'] for i in range(25)]))
    for event in events:
        models = [s for s in event['stage_inputs'] if s['stage'] == 'PerformXgBoostPrediction']
        features = event['prediction_features']
        if len(models) != len(features):
            raise ValueError('Replay model/feature multiplicity mismatch')
        for model, feature in zip(models, features):
            if (model['model'], model['method']) != (feature['model'], feature['method']):
                raise ValueError('Replay model/feature order mismatch')
            for axis in ('x', 'y'):
                if len(feature[axis]) != 25:
                    raise ValueError('Expected 25 raw Entry unions')
                key = model['counter'], model['model'], model['method'], axis
                expected[key].append((event['timestamp_ns'], feature[axis]))
    counts, differences = Counter(), []
    for key, rows in expected.items():
        candidates = [row for row in actual.get(key, [])
                      if rows[0][0] - 50_000_000 <= row[0] <= rows[-1][0] + 50_000_000]
        counts['replay'] += len(rows)
        if len(rows) != len(candidates):
            counts['unresolved'] += len(rows)
            continue
        for (stamp, reference), (live_stamp, values) in zip(rows, candidates):
            if abs(stamp - live_stamp) > 50_000_000:
                counts['unresolved'] += 1
                continue
            counts['matched'] += 1
            changed = {str(i): {'live': a, 'replay': b}
                       for i, (a, b) in enumerate(zip(values, reference)) if a != b}
            if not changed:
                counts['exact'] += 1
            else:
                differences.append(dict(counter=key[0], model=key[1], method=key[2],
                    axis=key[3], timestamp_ns=stamp, live_timestamp_ns=live_stamp,
                    differences=changed))
    return {'counts': dict(counts), 'differences': differences,
            'caveat': 'Raw union comparison; unused slots and missing-tag payload bits may differ harmlessly.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('replay', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    live = [row for line in args.trace.read_text().splitlines()
            if (row := parse_position_line(line)) is not None]
    result = compare_features(live, json.loads(args.replay.read_text())['position_trace']['events'])
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result['counts'], sort_keys=True))
