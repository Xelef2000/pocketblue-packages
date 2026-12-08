"""Offline Linux observer section differential; no live initialization or manager.

Each report family owns a cold zeroed state. Antenna counts and ready masks are
explicitly borrowed from a private Android fixture, not inferred as Linux state.
One ready probe follows each frame; this is not complete processing-window replay.
"""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'touch-re'))
from hid_bundles import report_layout, split_bundle
from pen_parser_sections import PenSections


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('binary', 'archive', 'fixture', 'capture', 'output'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    a.output.mkdir(exist_ok=False)
    sys.path.insert(0, str(a.archive.resolve()))
    from pen_fixture_runtime import FixtureRuntime
    fixture = FixtureRuntime(a.fixture)
    antennas = fixture.read(fixture.read(fixture.manifest['parser'] + 0x2c, '<Q')[0], '<2H')
    masks = fixture.read(0x2A3574, '<6I')
    states = [PenSections(bytes(0x7000), bytes(0xecec), antennas) for _ in range(2)]
    workers = [subprocess.Popen([str(a.binary.resolve()), '--stream'], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True) for _ in range(2)]
    counts = [dict(frames=0, actions=0, errors=0, ready_true=0) for _ in range(2)]
    try:
        with a.capture.open() as source:
            meta = json.loads(next(source))
            layout = report_layout(bytes.fromhex(meta['descriptor_hex']))
            lengths = {rid: v['bytes'] for (kind, rid), v in layout.items() if kind == 'input'}
            for line in source:
                record = json.loads(line)
                if record['kind'] != 'hid':
                    continue
                for _, frame in split_bundle(bytes.fromhex(record['hex']), lengths):
                    if frame[0] not in (11, 13, 26, 61, 63, 76):
                        continue
                    panel = int(frame[0] in (61, 63, 76))
                    s, worker, count = states[panel], workers[panel], counts[panel]
                    size = struct.unpack_from('<I', frame, 10)[0]
                    declared = struct.unpack_from('<I', frame, 3)[0] + 3
                    assert 7 <= size <= 5007 and declared == size + 10 and declared <= len(frame)
                    assert struct.unpack_from('<H', frame, 14)[0] == 0xff00
                    actions = [['process', list(frame[17:17 + size - 7]), 0], ['ready', list(masks)]]
                    q = dict(antennas=antennas, actions=actions, fill=[0, 0], resume=count['frames'] > 0)
                    s.protocol_update = None
                    expected = []
                    for action in actions:
                        before = (bytes(s.parser), bytes(s.info))
                        try:
                            value = s.process(bytes(action[1]), action[2]) if action[0] == 'process' else s.ready(action[1])
                            result = dict(ok=value)
                            if action[0] == 'ready' and value:
                                count['ready_true'] += 1
                        except (ValueError, IndexError, struct.error):
                            result = dict(error=True)
                            count['errors'] += 1
                        patches = {}
                        for key, old in zip(('parser', 'info'), before):
                            new = getattr(s, key)
                            patches[key] = [[i, y] for i, (x, y) in enumerate(zip(old, new)) if x != y]
                        expected.append(dict(**patches, protocol=s.protocol_update, result=result))
                    worker.stdin.write(json.dumps(q) + '\n')
                    worker.stdin.flush()
                    actual = json.loads(worker.stdout.readline())
                    if actual != dict(ok=expected):
                        (a.output / 'mismatch.json').write_text(json.dumps(dict(seq=record['seq'], panel=panel, actual=actual, expected=expected)))
                        raise AssertionError((record['seq'], panel))
                    count['frames'] += 1
                    count['actions'] += len(actions)
        summary = dict(scope='cold-state section process plus one ready probe per frame; no manager or live calibration',
                       antennas=antennas, masks=masks, panels=counts,
                       sha256={key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in
                               [('binary', a.binary), ('archive', a.archive), ('fixture', a.fixture), ('capture', a.capture),
                                ('validator', Path(__file__)),
                                ('section_reference', Path(__file__).resolve().parents[1] / 'touch-re/pen_parser_sections.py'),
                                ('framing_reference', Path(__file__).resolve().parents[1] / 'touch-re/hid_bundles.py')]})
        (a.output / 'verification.json').write_text(json.dumps(summary, indent=2) + '\n')
        print(json.dumps(summary, indent=2))
    finally:
        for worker in workers:
            worker.stdin.close()
            worker.stdout.close()
            worker.wait(timeout=10)


if __name__ == '__main__':
    main()
