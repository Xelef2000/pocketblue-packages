"""Compare Rust against the Python evaluator using caller-supplied private data."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'touch-re'))
from pen_decision_program import DecisionProgram, double_bits
from pen_decision_graph import as_double

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('fixture', type=Path)
parser.add_argument('binary', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
args.output.mkdir(mode=0o700, exist_ok=False)
with zipfile.ZipFile(args.fixture) as archive:
    raw = archive.read('programs.json')
    manifest = json.loads(archive.read('manifest.json'))
assert hashlib.sha256(raw).hexdigest() == manifest['programs_sha256']
(args.output / 'programs.json').write_bytes(raw)
models = json.loads(raw)
expected = []
counts = {}
start = time.perf_counter()
with (args.output / 'queries.jsonl').open('w') as stream:
    for model, data in sorted(models.items()):
        program = DecisionProgram(data['operations'], dict(data['constants']))
        pool = {0, double_bits(-0.), double_bits(1.), double_bits(-1.),
                double_bits(math.inf), double_bits(-math.inf), double_bits(math.nan),
                0xffffffff, 0x3ff00000ffffffff, 0x7ff80000ffffffff,
                0xfff8000000000000, 0x7ff0000000000001}
        for _, value in data['constants']:
            f = as_double(value)
            pool.update((value, double_bits(math.nextafter(f, -math.inf)),
                         double_bits(math.nextafter(f, math.inf))))
        pool = sorted(pool)
        rng = random.Random(int(model))
        vectors = [[v] * 25 for v in pool]
        vectors += [[rng.getrandbits(64) for _ in range(25)] for _ in range(128)]
        vectors += [[rng.choice(pool) for _ in range(25)] for _ in range(128)]
        for features in vectors:
            expected.append(program.evaluate_bits(features))
            stream.write(json.dumps(dict(model=model, features=features)) + '\n')
        counts[model] = len(vectors)
        print(f'model {model}: {len(vectors)} reference cases', flush=True)
reference_seconds = time.perf_counter() - start
start = time.perf_counter()
with (args.output / 'queries.jsonl').open() as queries:
    result = subprocess.run([str(args.binary.resolve()), str(args.output / 'programs.json')],
                            stdin=queries, capture_output=True, text=True, check=True)
rust_seconds = time.perf_counter() - start
(args.output / 'rust-results.txt').write_text(result.stdout)
actual = [int(line) for line in result.stdout.splitlines()]
assert len(actual) == len(expected), (len(actual), len(expected))
for index, (a, b) in enumerate(zip(actual, expected)):
    assert a == b, (index, hex(a), hex(b))
summary = dict(models=len(models), exact_cases=len(expected), per_model=counts,
               fixture_sha256=hashlib.sha256(args.fixture.read_bytes()).hexdigest(),
               programs_sha256=hashlib.sha256(raw).hexdigest(),
               binary_sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(),
               reference_generation_seconds=reference_seconds, rust_batch_seconds=rust_seconds,
               timing_caveat='Reference timing includes vector generation and JSON serialization; not a fair speedup benchmark')
(args.output / 'verification.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary), flush=True)
