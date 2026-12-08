"""Read-only HID descriptor lengths and strict stock input-bundle splitting.

No vendor bytes/constants or algorithms embedded. Lengths come from a supplied
HID descriptor. Reject unknown/truncated bundles rather than silently padding.
This is a framing tool, not a digitizer algorithm or a HID field-value decoder.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path


def report_layout(descriptor):
    global_state = {"page": 0, "size": 0, "count": 0, "id": 0}
    stack, collections, usages = [], [], []
    layouts = {}
    pos = 0
    collection_index = 0
    while pos < len(descriptor):
        prefix = descriptor[pos]
        pos += 1
        if prefix == 0xfe:
            raise ValueError("unsupported long HID item")
        size = (0, 1, 2, 4)[prefix & 3]
        if pos + size > len(descriptor):
            raise ValueError("truncated HID item")
        value = int.from_bytes(descriptor[pos:pos+size], 'little')
        pos += size
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == 1:
            field = {0: "page", 7: "size", 8: "id", 9: "count"}.get(tag)
            if field:
                if field == "id" and not 1 <= value <= 255:
                    raise ValueError("invalid explicit report ID")
                global_state[field] = value
            elif tag == 10:
                stack.append(global_state.copy())
            elif tag == 11:
                if not stack:
                    raise ValueError("HID global stack underflow")
                global_state = stack.pop()
        elif kind == 2 and tag == 0:
            usages.append(value if size == 4 else global_state['page'] << 16 | value)
        elif kind == 0:
            if tag == 10:
                # Repeated collections may have identical usages but distinct
                # service identities; never merge them by usage alone.
                collections.append((collection_index, value, usages[0] if usages else None))
                collection_index += 1
            elif tag == 12:
                if not collections:
                    raise ValueError("HID collection underflow")
                collections.pop()
            elif tag in (8, 9, 11):
                name = {8: 'input', 9: 'output', 11: 'feature'}[tag]
                key = (name, global_state['id'])
                item = layouts.setdefault(key, {'bits': 0, 'collections': []})
                item['bits'] += global_state['size'] * global_state['count']
                path = tuple(collections)
                if path not in item['collections']:
                    item['collections'].append(path)
            usages = []
        elif kind == 3:
            raise ValueError("reserved HID item type")
    if stack or collections:
        raise ValueError("unclosed HID stack/collection")
    for (kind, report_id), item in layouts.items():
        item['bytes'] = (item['bits'] + 7) // 8 + bool(report_id)
        if not item['bytes']:
            raise ValueError("empty report")
    return layouts


def split_bundle(data, lengths):
    if not data:
        raise ValueError("empty bundle")
    if 0 in lengths:
        raise ValueError("bundle splitting requires numbered reports")
    parts, offset = [], 0
    while offset < len(data):
        report_id = data[offset]
        size = lengths.get(report_id)
        if size is None or size <= 0:
            raise ValueError(f"unknown input ID 0x{report_id:02x} at offset {offset}")
        if offset + size > len(data):
            raise ValueError(f"truncated ID 0x{report_id:02x} at {offset}: need {size}, have {len(data)-offset}")
        parts.append((offset, data[offset:offset+size]))
        offset += size
    return parts


def analyze(descriptor_path, capture_path):
    descriptor = descriptor_path.read_bytes()
    layout = report_layout(descriptor)
    lengths = {rid: v['bytes'] for (kind, rid), v in layout.items() if kind == 'input'}
    reports, bundles, errors, first_ids = Counter(), Counter(), [], Counter()
    evdev, dropped, total = 0, 0, 0
    footer = None
    with capture_path.open() as stream:
        for line, text in enumerate(stream, 1):
            record = json.loads(text)
            if record['kind'] == 'hid':
                data = base64.b64decode(record['bytes'], validate=True)
                total += 1
                if data:
                    first_ids[f"0x{data[0]:02x}"] += 1
                try:
                    parts = split_bundle(data, lengths)
                except ValueError as error:
                    errors.append({'line': line, 'error': str(error)})
                    continue
                bundles[len(parts)] += 1
                for offset, part in parts:
                    reports[f"0x{part[0]:02x}/{len(part)}"] += 1
            elif record['kind'] == 'event':
                evdev += 1
                dropped += record['type'] == 0 and record['code'] == 3
            elif record['kind'] == 'end':
                footer = record
    return {'descriptor_sha256': hashlib.sha256(descriptor).hexdigest(),
            'capture': str(capture_path), 'hid_reads': total,
            'first_ids_only': dict(first_ids), 'reports': dict(reports),
            'reports_per_read': dict(bundles), 'errors': errors,
            'evdev_events': evdev, 'syn_dropped': dropped, 'footer': footer,
            'input_layout': {f'0x{rid:02x}': item for (kind, rid), item in layout.items() if kind == 'input'},
            'limitation': 'Exact framing does not establish lossless HID delivery or algorithm equivalence.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('descriptor', type=Path)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.descriptor, args.capture)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('hid_reads', 'reports', 'reports_per_read', 'evdev_events', 'syn_dropped')}))
    print(f"Framing errors: {len(result['errors'])}")
    if result['errors'] or result['footer'] is None:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
