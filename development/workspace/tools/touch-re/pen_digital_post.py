"""Owned digital postprocessing for legacy and Hasta decoded inputs."""

import struct
from pen_hasta_digital import HastaDigital


class DigitalPost:
    def __init__(self, data, mappings, thresholds):
        self.data = bytearray(data)
        self.mappings = mappings
        self.thresholds = thresholds

    def get(self, offset):
        return struct.unpack_from("<I", self.data, offset)[0]

    def put(self, offset, value):
        struct.pack_into("<I", self.data, offset, value & 0xFFFFFFFF)

    def update(self, source):
        def get(offset, fmt="I"):
            return struct.unpack_from("<" + fmt, source, offset)[0]

        detection = get(0xD0, "i")
        data = self.data
        if source[0xB0] != 4:
            if detection < 2:
                first, second = source[0xDC] == 1, source[0xDD] == 1
                mapping = self.mappings[0 if first else 1] if first != second else 0
                if mapping == 128:
                    mapping = 0
                self.put(0x168C, {4: 2, 8: 3}.get(mapping, 1))
                if get(0xB8):
                    self.put(0x1660, get(0xB8))
                    data[0x1694] = 0
                elif self.get(0x1658) == 2 and mapping not in (4, 8):
                    if data[0x1694] < 90:
                        data[0x1694] += 1
                    else:
                        self.put(0x1660, 1)
                if get(0x1C):
                    self.put(0x1688, get(0x1C))
            elif (
                detection == 3
                and self.get(0x1658) == 1
                and not source[0xDC]
                and not source[0xDD]
            ):
                data[0x1700] = (data[0x1700] + 1) & 255
                if data[0x1700] > 1:
                    data[0x1700] = 0
                    self.put(0x168C, 1)
                return
            data[0x1700] = 0
            return
        state = HastaDigital(data[0x1588:0x1658], self.thresholds)
        output = bytes(24)
        if detection < 2:
            count = source[0x120]
            if count > 8:
                raise ValueError("Unbounded Hasta input count")
            output = state.run(
                output,
                source[0x118 : 0x118 + count],
                struct.unpack_from("<" + str(count) + "i", source, 0xF8),
                count,
                6 if data[0x16D4] == 1 else 7,
                source[0x128],
                get(0x18),
            )
            data[0x16D4] = int(data[0x16D4] == 0)
        else:
            output = state.no_detection(output)
        data[0x1588:0x1658] = state.data
        if not output[13]:
            return
        identity = struct.unpack_from("<I", output)[0]
        if identity or not self.get(0x1664) and self.get(0x1688):
            identity = identity or self.get(0x1688)
            cycle = get(0x18)
            if self.get(0x1664) == identity:
                if (cycle - self.get(0x166C)) & 0xFFFFFFFF < 101:
                    self.put(0x1668, self.get(0x1668) + 1)
            else:
                self.put(0x1668, 0)
            self.put(0x1664, identity)
            self.put(0x166C, cycle)
        data[0x16CC:0x16D0] = output[16:20]
        data[0x16D0] = output[4]
        data[0x16D1:0x16D4] = bytes((output[22], output[20], output[21]))
        button = struct.unpack_from("<I", output, 8)[0]
        if button == 0:
            self.put(0x165C, 1)
        elif button == 1:
            self.put(0x165C, self.get(0x168C))
        elif button == 2:
            self.put(0x165C, 2)
        if output[12] and self.get(0x165C) == 1:
            self.put(0x165C, 0)
