"""Private pinned-predictor sensitivity audit; not independent model validation."""
import argparse
from collections import defaultdict
import importlib.util
import json
from pathlib import Path

from unicorn import UC_HOOK_MEM_READ, arm64_const as arm

from compare_pen_stages import parse_position_line
from stock_runtime import SHA256


def audit(library, replay, trace, counter):
    if (replay.get('library_sha256') != SHA256 or replay.get('failure') is not None
            or replay.get('stop_reason') != 'end_of_capture'):
        raise ValueError('Expected completed pinned-stock replay')
    spec = importlib.util.spec_from_file_location('pen_init', Path(__file__).with_name('probe-pen-init.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    runtime, _, _ = module.initialize(library, stats_counters=True, project_models=True)
    database = runtime.symbol('_ZZN21ConfigurationDataBase8InstanceEvE8instance')

    def nodes(root):
        result, seen = [], set()
        def walk(node):
            if not node:
                return
            if node in seen or len(seen) >= 32:
                raise ValueError('Invalid registry tree')
            seen.add(node)
            walk(runtime.read(node, '<Q')[0])
            result.append(node)
            walk(runtime.read(node + 8, '<Q')[0])
        walk(root)
        return result

    registry = {}
    for model in nodes(runtime.read(database + 16, '<Q')[0]):
        kind = runtime.read(model + 32, '<I')[0]
        for vendor in nodes(runtime.read(model + 48, '<Q')[0]):
            registry[kind, runtime.read(vendor + 32, '<B')[0]] = runtime.read(vendor + 40, '<QQ')
    pending, live = {}, {}
    for line in trace.splitlines():
        row = parse_position_line(line)
        if row is None:
            continue
        if row['stage'] == 'position_model':
            pending[row['object']] = row
        elif row['stage'] in ('position_features_x', 'position_features_y'):
            source = pending.get(row['object'])
            if source and source['counter'] == counter:
                live.setdefault((row['model'], row['method'], row['stage'][-1]), []).append(
                    (row['timestamp_ns'], [row[f'f{i}'] for i in range(25)]))
    features = runtime.alloc(200)
    reads = set()
    def read_hook(uc, access, address, size, value, unused):
        reads.update(range((address-features)//8, (address+size-1-features)//8+1))
    runtime.uc.hook_add(UC_HOOK_MEM_READ, read_hook, begin=features, end=features+199)
    def evaluate(pointer, values):
        runtime.write(features, '<25Q', *values)
        reads.clear()
        runtime.call(pointer, features)
        return {'bits': runtime.uc.reg_read(arm.UC_ARM64_REG_D0), 'read_slots': sorted(reads)}
    expected = defaultdict(list)
    for event in replay['position_trace']['events']:
        models = [r for r in event['stage_inputs'] if r['stage'] == 'PerformXgBoostPrediction']
        if len(models) != len(event['prediction_features']):
            raise ValueError('Replay model/feature multiplicity mismatch')
        for source, f in zip(models, event['prediction_features']):
            if (source['model'], source['method']) != (f['model'], f['method']):
                raise ValueError('Replay model/feature order mismatch')
            if source['counter'] != counter:
                continue
            for axis in ('x', 'y'):
                key = f['model'], f['method'], axis
                expected[key].append((event['timestamp_ns'], f[axis]))
    results = []
    for (model, method, axis), rows in expected.items():
        candidates = [(stamp, values) for stamp, values in live.get((model, method, axis), [])
                      if rows[0][0]-50_000_000 <= stamp <= rows[-1][0]+50_000_000]
        if len(candidates) != len(rows):
            raise ValueError('Feature multiplicity mismatch')
        for (stamp, reference), (live_stamp, actual) in zip(rows, candidates):
            if abs(stamp-live_stamp) >= 50_000_000:
                raise ValueError('Feature time mismatch')
            hybrid = reference[:8] + actual[8:]
            for (kind, vendor), pointers in registry.items():
                if kind != model:
                    continue
                pointer = pointers[axis == 'y']
                results.append(dict(model=kind, method=method, vendor=vendor, axis=axis,
                    timestamp_ns=stamp, replay=evaluate(pointer, reference),
                    live=evaluate(pointer, actual), extended_slots_only=evaluate(pointer, hybrid)))
    if not results:
        raise ValueError('No predictor inputs matched')
    return dict(counter=counter, results=results,
                scope='stock predictor sensitivity, all registered vendors; not vendor identification or parity')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    parser.add_argument('replay', type=Path)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--counter', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.library, json.loads(args.replay.read_text()), args.trace.read_text(), args.counter)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'counter': result['counter'], 'evaluations': len(result['results']),
                      'changed_predictions': sum(r['live']['bits'] != r['replay']['bits']
                                                 for r in result['results']),
                      'scope': result['scope']}))
