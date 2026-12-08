#!/usr/bin/env python3
"""Read captured D6 frames and show button signals around selected epoch times."""
import argparse
import struct


def reports(data, start, end):
    while start + 7 <= end:
        size = struct.unpack_from('<I', data, start)[0]
        if size < 7 or start + size > end:
            raise ValueError('Invalid HID frame boundary')
        kind = data[start+5]
        cursor, limit = start+7, start+size
        if kind == 0:
            yield from reports(data, cursor, limit)
        elif kind == 255:
            while cursor+4 <= limit:
                typ, _, length = struct.unpack_from('<BBH', data, cursor)
                cursor += 4
                if cursor+length > limit:
                    raise ValueError('Invalid report boundary')
                yield typ, data[cursor:cursor+length]
                cursor += length
        start += size


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw')
    p.add_argument('epochs', type=float, nargs='+')
    args = p.parse_args()
    row = struct.Struct('<II9h9h4b')
    with open(args.raw, 'rb') as stream:
        while header := stream.read(10):
            ns, size = struct.unpack('<QH', header)
            data = stream.read(size)
            if len(data) != size:
                raise ValueError('Truncated raw report')
            t = ns/1e9
            if min(abs(t-e) for e in args.epochs) > .08:
                continue
            meta = None
            end = 3 + struct.unpack_from('<I', data, 3)[0]
            for typ, payload in reports(data, 3, end):
                if typ == 0x5f:
                    meta = struct.unpack_from('<IBB', payload)
                if typ != 0x5c:
                    continue
                n = payload[4]
                dtype = payload[9]
                if dtype not in (6, 7, 9, 10):
                    continue
                xs = [row.unpack_from(payload, 12+i*48) for i in range(n)]
                ys = [row.unpack_from(payload, 12+(n+i)*48) for i in range(n)]
                mags = [x[1]+y[1] for x,y in zip(xs,ys)]
                phase = (xs[0][6]+ys[0][6], xs[0][15]+ys[0][15]) if n else None
                print(f'{t:.6f} panel={data[0]:02x} type={dtype:x} meta={meta} mag={mags} phase={phase}')


if __name__ == '__main__':
    main()
