"""Strict paired-Android HID input for touch replay; no input synthesis."""
import base64
import json
import struct
from hid_bundles import report_layout, split_bundle

# Corresponding collection-2/3 envelopes in the captured D6 descriptor.
# Mixed pen reports can carry a full touch heat section as well.
TOUCH_REPORT_REGIONS = {0x08: 0, 0x0a: 0, 0x0b: 0,
                        0x3a: 1, 0x3c: 1, 0x3d: 1}


def heat_sections(frame):
    """Locate supported sections within declared payload, excluding HID padding."""
    if len(frame) < 10 or frame[0] not in TOUCH_REPORT_REGIONS:
        raise ValueError('Not a supported heat-family envelope')
    end = 3 + struct.unpack_from('<I', frame, 3)[0]
    if end < 10 or end > len(frame):
        raise ValueError('Invalid declared payload length')
    pos, heat, auxiliary = 10, None, None
    while pos < end:
        if end-pos < 7:
            raise ValueError('Truncated section header')
        size, kind = struct.unpack_from('<IH', frame, pos)
        if size < 7 or pos+size > end:
            raise ValueError('Section exceeds declared payload')
        if kind == 0x100 and heat is None:
            if size != 646 or struct.unpack_from('<BBII', frame, pos+6) != (1, 8, 0, 630):
                raise ValueError('Unsupported heat encoding')
            heat = pos
        elif kind == 0xff00 and auxiliary is None:
            auxiliary = (pos+7, size-7)
        else:
            raise ValueError('Unsupported or duplicate section')
        pos += size
    if auxiliary is None:
        raise ValueError('Missing auxiliary section')
    return heat, auxiliary


def paired_records(path, descriptor):
    layout = report_layout(descriptor)
    lengths = {rid: item['bytes'] for (kind, rid), item in layout.items() if kind == 'input'}
    metadata = ended = False
    sequence = 0
    previous_ns = -1
    with open(path) as stream:
        for line in stream:
            row = json.loads(line)
            kind = row['kind']
            if ended:
                raise ValueError('Data after capture footer')
            if kind == 'metadata':
                if metadata or sequence or row.get('clock') != 'CLOCK_MONOTONIC':
                    raise ValueError('Invalid capture metadata/clock')
                metadata = True
            elif kind == 'hid':
                if not metadata or row['seq'] != sequence + 1:
                    raise ValueError('Missing metadata or non-contiguous HID sequence')
                sequence = row['seq']
                ns = row['read_mono_ns']
                if type(ns) is not int or ns < previous_ns:
                    raise ValueError('Invalid or decreasing HID timestamp')
                previous_ns = ns
                for _, frame in split_bundle(base64.b64decode(row['bytes'], validate=True), lengths):
                    yield ns, frame
            elif kind == 'event':
                if row['type'] == 0 and row['code'] == 3:
                    raise ValueError('Capture has SYN_DROPPED; not a lossless reference')
            elif kind == 'end':
                ended = True
            else:
                raise ValueError(f'Unsupported capture record kind: {kind}')
    if not metadata or not ended:
        raise ValueError('Incomplete paired capture')
