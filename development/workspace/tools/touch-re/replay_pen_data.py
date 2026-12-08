"""Replay saved HID pen reports with private data and owned Python algorithms."""
import argparse
import base64
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import struct
from hid_bundles import report_layout, split_bundle
from pen_fixture_runtime import FixtureRuntime
from pen_parser_sections import PenSections
from pen_voltage_fixture import install as install_voltage
from reference_pen_manager_flow_hook import make_manager_flow
from reference_pen_manager_tracking_hook import run_manager_tracking


def replay(fixture, descriptor, capture, limit):
    r = FixtureRuntime(fixture)
    manifest = r.manifest
    for path, key in [(descriptor, 'descriptor_sha256'), (capture, 'capture_sha256')]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[key]:
            raise ValueError('Capture/descriptor differs from initialized fixture')
    manager, parser, info = (manifest[key] for key in ('manager', 'parser', 'info'))
    clock = {'timestamp': 0, 'wall_offset': None}
    writes = []
    def clock_gettime(kind, pointer):
        if kind != 1:
            raise ValueError('Unsupported clock')
        r.write(pointer, '<qq', *divmod(clock['timestamp'], 1000000000))
        return 0
    def wall_time(pointer):
        if clock['wall_offset'] is None:
            raise ValueError('Missing wall clock anchor')
        seconds = (clock['timestamp'] + clock['wall_offset']) // 1000000000
        if pointer:
            r.write(pointer, '<q', seconds)
        return seconds
    def storage_write(this, key, buffer, size, option):
        if this != r.read(manager + 0x34D8, '<Q')[0] or (key, size, option) != (1, 241, 0):
            raise ValueError('Unsupported private storage write')
        r.uc.mem_read(buffer, size)
        writes.append({'key': key, 'size': size})
        return 0
    r.callbacks.update(clock_gettime=clock_gettime, time=wall_time,
                       research_storage_write=storage_write)
    r.callbacks['_ZNSt3__16chrono12steady_clock3nowEv'] = lambda: clock['timestamp']
    run, stats = make_manager_flow(r)
    voltage, voltage_step = (None, None)
    if manifest.get('voltage_snapshot'):
        voltage, voltage_step = install_voltage(r, manager, manifest['voltage_snapshot'],
                                                manifest['library_sha256'])
    masks = r.read(0x2A3574, '<6I')
    feedback = r.symbol('_ZZN15FeedbackManager8InstanceEvE8instance')
    guard = r.symbol('_ZGVZN15FeedbackManager8InstanceEvE8instance')
    def parse(payload=None):
        stage = PenSections(r.uc.mem_read(parser, 0x7000), r.uc.mem_read(info, 0xECEC),
                            r.read(r.read(parser + 0x2C, '<Q')[0], '<2H'))
        result = False
        if payload is not None:
            if not 0 < len(payload) <= 5000:
                raise ValueError('Unsupported pen payload size')
            struct.pack_into('<Q', stage.parser, 0x14, info)
            stage.process(payload, 0)
        else:
            result = stage.ready(masks)
        r.uc.mem_write(parser, stage.parser)
        r.uc.mem_write(info, stage.info)
        if stage.protocol_update is not None:
            if not r.read(guard, '<B')[0] & 1:
                raise ValueError('Feedback manager not initialized')
            r.write(feedback + 0x348, '<B', stage.protocol_update)
        return result
    lengths = {rid: value['bytes'] for (kind, rid), value in report_layout(descriptor.read_bytes()).items()
               if kind == 'input'}
    accepted = {0x0B, 0x0D, 0x1A}
    if manifest['include_pen_control']:
        accepted.add(7)
    if manifest['include_pen_recontact_control']:
        accepted.add(0x39)
    rows, counts, failure = [], Counter(), None
    stopped = False
    try:
        with capture.open() as stream:
            for line in stream:
                record = json.loads(line)
                if record['kind'] == 'metadata':
                    clock['wall_offset'] = int(datetime.fromisoformat(record['wall_utc']).timestamp() * 1e9) - record['mono_ns']
                if record['kind'] != 'hid':
                    continue
                clock['timestamp'] = record['read_mono_ns']
                for offset, frame in split_bundle(base64.b64decode(record['bytes'], validate=True), lengths):
                    if frame[0] not in accepted:
                        counts[f'skipped_{frame[0]:02x}'] += 1
                        continue
                    declared = struct.unpack_from('<I', frame, 3)[0] + 3
                    section_size = struct.unpack_from('<I', frame, 10)[0]
                    if (declared > len(frame) or section_size < 7 or declared != 10 + section_size
                            or struct.unpack_from('<H', frame, 14)[0] != 0xFF00):
                        raise ValueError('Unsupported pen envelope')
                    r.write(info + 0x215C, '<I', struct.unpack_from('<H', frame, 1)[0])
                    parse(frame[17:17 + section_size - 7])
                    error = r.read(parser + 12, '<I')[0]
                    if error:
                        raise ValueError(f'Parser error {error:#x}')
                    row = dict(hid_seq=record['seq'], offset=offset, id=frame[0],
                               timestamp_ns=clock['timestamp'], windows=[])
                    rows.append(row)
                    counts['parsed_reports'] += 1
                    for index in range(9):
                        if not parse():
                            break
                        if index == 8:
                            raise ValueError('Pen window bound exceeded')
                        source = info + 0xD94C
                        window = dict(type=r.read(source + 0x30, '<I')[0],
                                      lift=r.read(source + 0x1350, '<B')[0])
                        row['windows'].append(window)
                        counts['ready_windows'] += 1
                        if voltage_step:
                            voltage_step()
                        run(manager, source, 1)
                        counts['processed_windows'] += 1
                        count = r.read(manager, '<B')[0]
                        if count > 9:
                            raise ValueError('Pen output bound exceeded')
                        window['report_count'] = count
                        window['intermediate_reports_hex'] = [r.uc.mem_read(manager + 4 + i * 32, 32).hex()
                                                              for i in range(count)]
                        if manifest['tracking_feedback'] and count:
                            run_manager_tracking(r, 0x36560C, [manager, manager + 4 + (count - 1) * 32, 1])
                    if len(rows) >= limit:
                        stopped = True
                        break
                if stopped:
                    break
    except (RuntimeError, ValueError) as error:
        failure = str(error)
    return dict(scope='data-only private-fixture pen replay; no native execution or ELF loading',
                fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                capture_sha256=manifest['capture_sha256'], descriptor_sha256=manifest['descriptor_sha256'],
                library_sha256=manifest['library_sha256'], frames=rows, summary=counts,
                failure=failure, stop_reason='failure' if failure else 'limit' if stopped else 'end_of_capture',
                manager_stats=stats, captured_voltage_seed=voltage, emulated_storage_writes=writes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('fixture', 'descriptor', 'capture', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--limit', type=int, default=50000)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50000 or args.output.exists():
        parser.error('limit must be 1..50000 and output must not exist')
    result = replay(args.fixture, args.descriptor, args.capture, args.limit)
    with args.output.open('x') as stream:
        json.dump(result, stream)
    print(json.dumps({key: result[key] for key in ('summary', 'failure', 'stop_reason')}))
    if result['failure']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
