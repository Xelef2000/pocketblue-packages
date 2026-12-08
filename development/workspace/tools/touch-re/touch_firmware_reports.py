"""Firmware blobs to retained detector-report storage, with explicit geometry."""
import struct


class FirmwareReports:
    def __init__(self):
        self.records = [bytes(52) for _ in range(20)]
        self.count = 0
        self.position = (0., 0.)
        self.history_flags = (0, 0)

    def decode(self, blobs, *, width, height):
        if len(blobs) > 20:
            raise ValueError('At most twenty firmware blobs are supported')
        count = 0
        for index, blob in enumerate(blobs):
            if blob.classification in (9, 10):
                continue
            record = bytearray(self.records[count])
            struct.pack_into('<2f', record, 0, blob.x, blob.y)
            struct.pack_into('<4H', record, 0x18, *blob.bounds)
            struct.pack_into('<2H', record, 0x20, blob.age, blob.age)
            for offset, value in ((0x26, blob.classification), (0x27, blob.flags),
                    (0x28, blob.flags), (0x29, blob.noise), (0x2a, blob.area),
                    (0x2e, blob.border_flags), (0x2f, index), (0x30, 1), (0x31, 1)):
                record[offset] = value
            struct.pack_into('<H', record, 0x2c, 0x100)
            record[0x32] = int(blob.x <= 1. or blob.y <= 1.
                              or float(width)-2. <= blob.x or float(height)-2. <= blob.y)
            left, top, right, bottom = blob.bounds
            span = (max(bottom-top, right-left)+1) & 255
            struct.pack_into('<f', record, 0x10, 3. if span < 3 else float(span*2))
            self.position = (blob.x, blob.y)
            edges = int(left == 0 or right == width-1)+int(top == 0 or bottom == height-1)
            self.history_flags = (int(edges != 0), int(edges > 1))
            self.records[count] = bytes(record)
            count += 1
        self.count = count
        return tuple(self.records[:count])

    def handoff_report(self, index=0):
        """Copy antenna coordinates into the downstream handoff input fields.

        This prepares data only; tracker eligibility must be supplied separately.
        """
        if not 0 <= index < self.count:
            raise ValueError('No firmware report at this index')
        report = bytearray(self.records[index])
        report[8:16] = report[:8]
        return bytes(report)
