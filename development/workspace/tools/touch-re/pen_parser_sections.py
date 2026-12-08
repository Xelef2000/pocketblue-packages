"""Independent bounded pen section updates with caller-owned scalar storage.

This first section subset does not decode complete pen packets. Storage offsets
are the explicit research format; pointer fields are never read by this module.
"""

import struct

ERROR_SIZE = 0x80000030


class PenSections:
    def __init__(self, parser, info, antennas):
        self.parser = bytearray(parser)
        self.info = bytearray(info)
        self.antennas = tuple(antennas)
        self.protocol_update = None

    def mark(self, bits, window=None):
        offset = 0x85B if window is None else 0x85F + window * 0xE30
        value = struct.unpack_from("<I", self.parser, offset)[0]
        struct.pack_into("<I", self.parser, offset, value | bits)

    def window(self, kind, counter):
        if kind == 6:
            self.parser[0x49] = 1
            return 0
        if kind == 10:
            if self.parser[0x49]:
                self.parser[0x4A] = counter
                self.parser[0x49] = 0
            return 3 if self.parser[0x4A] == counter else 4
        return {7: 1, 8: 6, 9: 2, 11: 5}.get(kind)

    def apply(self, section):
        if len(section) < 4:
            raise ValueError("Truncated pen section")
        kind, length = section[0], struct.unpack_from("<H", section, 2)[0]

        def need(n):
            if len(section) < n:
                raise ValueError("Truncated pen section fields")

        def copy(target, destination, source, size):
            need(source + size)
            target[destination : destination + size] = section[source : source + size]

        def value(offset, fmt):
            need(offset + struct.calcsize("<" + fmt))
            return struct.unpack_from("<" + fmt, section, offset)[0]

        def put(target, offset, fmt, value):
            struct.pack_into("<" + fmt, target, offset, value)

        info, parser = self.info, self.parser
        if kind == 0:
            if length != 8:
                return 0x80000029
            put(parser, 0x39, "I", value(5, "B"))
            copy(parser, 0x3D, 8, 4)
            put(parser, 0x34, "I", value(6, "H"))
            copy(info, 0xD808, 8, 4)
            copy(info, 0xD80C, 6, 2)
            copy(info, 0xD80E, 5, 1)
            put(info, 0xD80F, "B", 1)
        elif kind == 87:
            if length != 64:
                return ERROR_SIZE
            copy(info, 0xD96A, 0x12, 1)
            copy(info, 0xECA4, 4, 4)
            for offset in (0xECA0, 0xD960):
                put(info, offset, "I", value(0xC, "H"))
            put(info, 0xD974, "I", value(0x10, "B"))
            copy(info, 0xD967, 0xE, 2)
            copy(info, 0xEC98, 8, 4)
            put(info, 0xD96B, "B", value(0x11, "B") == 1)
            self.mark(1)
        elif kind in (88, 128):
            modern = kind == 128
            if length != (100 if modern else 96):
                return ERROR_SIZE
            if any(n > 112 for n in self.antennas):
                raise ValueError("Unsupported bitmap antenna count")
            copy(info, 0xD9C8, 4, 48)
            copy(info, 0xD9F8, 52, 1)
            copy(info, 0xDA04, 102 if modern else 96, 1)
            if modern:
                copy(info, 0xD9FC, 56, 8)
                copy(info, 0xEC24, 56, 8)
                copy(info, 0xDA05, 64, 12)
            else:
                for dst, src in (
                    (0xD9FC, 54),
                    (0xEC24, 54),
                    (0xDA00, 56),
                    (0xEC28, 56),
                ):
                    put(info, dst, "I", value(src, "H"))
                copy(info, 0xDA05, 58, 12)
            info[0xDA11:0xDC51] = bytes(0x240)
            for count, src, dst in zip(
                self.antennas, (76, 90) if modern else (70, 84), (0xDA11, 0xDB31)
            ):
                for i in range(count):
                    put(info, dst + i, "B", (value(src + i // 8, "B") >> (i % 8)) & 1)
            self.mark(2)
        elif kind == 89:
            if length != 64:
                return ERROR_SIZE
            copy(info, 0xD988, 4, 64)
            self.mark(4)
        elif kind == 90:
            # Window selection mutates retained counters even on a size error.
            window = self.window(value(149, "B"), value(150, "B"))
            if window is None or length != 148:
                return ERROR_SIZE
            base = window * 0xE30
            copy(parser, base + 0x881, 150, 1)
            put(parser, base + 0x893, "I", value(149, "B"))
            copy(parser, base + 0x1630, 148, 1)
            copy(parser, base + 0xE9F, 4, 136)
            copy(parser, base + 0x1627, 144, 4)
            copy(parser, base + 0x162B, 140, 4)
            self.mark(8, window)
        elif kind == 91:
            x, y = self.antennas
            if length not in (8 + 4 * (x + y), 8 + 4 * ((x // 2) + (y // 2))):
                return ERROR_SIZE
            copy(info, 0xD96A, 8, 1)
            # Native always copies full antenna counts, including the alternate
            # length form. Require the actual readable source bytes explicitly.
            copy(info, 0xE7A4, 12, 4 * x)
            copy(info, 0xE534, 12 + 4 * x, 4 * y)
            self.mark(16)
        elif kind == 92:
            window = self.window(value(13, "B"), value(9, "B"))
            count = value(8, "B")
            if window is None or length != 12 + 96 * count:
                return ERROR_SIZE
            if count > 16:
                raise ValueError("Unsupported DFT antenna count")
            base = window * 0xE30
            put(parser, base + 0x893, "I", value(13, "B"))
            copy(parser, base + 0x881, 9, 1)
            copy(parser, base + 0x880, 8, 1)
            copy(parser, base + 0x86F, 4, 4)
            put(parser, base + 0x887, "I", value(12, "B"))
            copy(parser, base + 0x88F, 10, 2)
            copy(parser, base + 0xB9F, 16, 48 * count)
            copy(parser, base + 0x89F, 16 + 48 * count, 48 * count)
            self.mark(32, window)
        elif kind == 94:
            if length != 28:
                return ERROR_SIZE
            if any(n > 112 for n in self.antennas):
                raise ValueError("Unsupported bitmap antenna count")
            for axis, (count, source) in enumerate(zip(self.antennas, (4, 18))):
                base = 0xDC54 + axis * 0x128
                split = struct.unpack_from("<H", parser, 0x20 + axis * 2)[0]
                group = 0
                seen = 0
                for i in range(count):
                    bit = (value(source + i // 8, "B") >> (i % 8)) & 1
                    put(info, base + 6 + i, "B", bit)
                    seen |= bit
                    if i == split or i == count - 1:
                        put(info, base + 4 + group, "B", seen)
                        group = 1
                        seen = 0
                put(info, base, "I", struct.unpack_from("<I", info, 0xECA0)[0])
            self.mark(128)
        elif kind == 95:
            window_kind = value(9, "B")
            window = self.window(window_kind, value(8, "B"))
            if window is None or length != 16:
                return ERROR_SIZE
            base = window * 0xE30
            put(parser, base + 0x893, "I", window_kind)
            copy(parser, base + 0x881, 8, 1)
            copy(parser, base + 0x877, 4, 4)
            copy(parser, base + 0x899, 10, 1)
            put(parser, base + 0x87B, "B", window_kind - 6)
            if window_kind == 6:
                self.protocol_update = value(11, "B") == 1
            self.mark(256, window)
        elif kind == 98:
            window_kind = value(18, "B")
            if window_kind > 16:
                return 0x80000029
            window = self.window(window_kind, value(17, "B"))
            if window is None or length != 16:
                return ERROR_SIZE
            base = window * 0xE30
            copy(parser, base + 0x881, 17, 1)
            put(parser, base + 0x893, "I", window_kind)
            copy(parser, base + 0x1633, 4, 8)
            put(parser, base + 0x163B, "I", value(12, "B"))
            index = value(16, "B")
            if index >= 9:
                return 0x80000029
            copy(parser, base + 0x163F, 16, 1)
            put(parser, base + 0x1643 + index * 4, "I", value(13, "B"))
            put(parser, base + 0x1667 + index * 4, "I", value(14, "B"))
            copy(parser, base + 0x168B, 15, 1)
            self.mark(2048, window)
        elif kind == 99:
            put(info, 0xEC9C, "B", value(4, "B") == 1)
            if length != 4:
                return ERROR_SIZE
        elif kind == 93:
            if length != 12:
                return ERROR_SIZE
            copy(info, 0xD952, 14, 1)
            copy(info, 0xD94C, 4, 4)
            copy(info, 0xD953, 8, 4)
            self.mark(64)
        else:
            raise ValueError(f"Unsupported pen section {kind}")
        return 0

    def copy_window(self, index):
        """Deliver one retained window's essential fields to the processing input."""
        if not 0 <= index < 7:
            raise ValueError("Invalid pen window index")
        window = memoryview(self.parser)[
            0x863 + index * 0xE30 : 0x863 + (index + 1) * 0xE30
        ]

        def copy(dst, src, size):
            self.info[dst : dst + size] = window[src : src + size]

        kind = struct.unpack_from("<I", window, 0x30)[0]
        for dst, src, size in (
            (0xD97C, 0x30, 4),
            (0xD96A, 0x1E, 1),
            (0xD960, 0x14, 4),
            (0xD982, 0x36, 1),
            (0xD964, 0x18, 1),
            (0xEC35, 0xDCD, 1),
            (0xEC34, 0x1D, 1),
            (0xE4A4, 0x63C, 136),
            (0xEC2C, 0xDC4, 8),
            (0xD969, 0x1D, 1),
            (0xD958, 0xC, 4),
            (0xD970, 0x24, 4),
            (0xD978, 0x2C, 2),
            (0xEC38, 0xDD0, 12),
            (0xEC44, 0xDDC, 1),
            (0xEC90, 0xE28, 1),
        ):
            copy(dst, src, size)
        if kind in (7, 8, 10):
            self.info[0xD966] = self.info[0xD967]
        elif kind in (6, 9, 11):
            self.info[0xD966] = self.info[0xD968]
        count = window[0x1D]
        if count > 16:
            raise ValueError("Unsupported delivered DFT count")
        copy(0xE1A4, 0x33C, count * 48)
        copy(0xDEA4, 0x3C, count * 48)
        index = window[0xDDC]
        if index > 8:
            raise ValueError("Unsupported detection index")
        copy(0xEC48 + index * 4, 0xDE0 + index * 4, 4)
        copy(0xEC6C + index * 4, 0xE04 + index * 4, 4)

    def ready(self, required_masks):
        if len(required_masks) != 6:
            raise ValueError("Expected six window requirements")
        for index in range(7):
            offset = 0x85F + index * 0xE30
            if struct.unpack_from("<I", self.parser, offset)[0] != 0x928:
                continue
            struct.pack_into("<I", self.parser, offset, 0)
            kind = struct.unpack_from("<I", self.parser, offset + 0x34)[0]
            if 6 <= kind <= 11:
                present = struct.unpack_from("<I", self.parser, 0x85B)[0]
                if required_masks[kind - 6] & ~present:
                    return False
                self.copy_window(index)
                self.info[0xEC94:0xEC98] = self.info[0xECA4:0xECA8]
                return True
            break
        return bool(self.info[0xEC9C])

    def process(self, payload, region=0):
        """Process a valid bounded pen auxiliary stream; unsupported input fails.

        Error recovery for arbitrary malformed raw packets is outside this API.
        Individual section handlers expose their observed error codes separately.
        """
        if region not in (0, 1):
            raise ValueError("Unsupported parser region")
        parser, info = self.parser, self.info
        for off in (0xD8C1, 0x81, 0x82, 0x83, 0xD0E4, 0xEC, 0xD80F, 0xD815, 0xD8C0):
            info[off] = 0
        previous_region = struct.unpack_from("<I", parser, 0x1C)[0]
        if previous_region > 2:
            raise ValueError("Unsupported previous parser region")
        info[0xD84B + previous_region] = 0
        struct.pack_into("<I", info, 0xD818, 10000)
        info[0xD8D0:0xD930] = bytes(0x60)
        if not parser[0x48]:
            info[:0x81] = bytes(0x81)
        else:
            for off in (2, 0x70, 0, 0x50, 0x51, 0x56, 0x64, 7):
                info[off] = 0
        struct.pack_into("<I", parser, 0xC, 0)
        struct.pack_into("<I", parser, 0x85B, 0)
        for i in range(7):
            struct.pack_into("<I", parser, 0x85F + i * 0xE30, 0)
        info[0xEC9C] = 0
        struct.pack_into("<I", parser, 0x1C, region)
        self.protocol_update = None
        position = 0
        sections = 0
        while position < len(payload):
            if position + 4 > len(payload):
                raise ValueError("Truncated pen section header")
            kind = payload[position]
            length = struct.unpack_from("<H", payload, position + 2)[0]
            end = position + length + 4
            if end > len(payload):
                raise ValueError("Pen section exceeds payload")
            if kind <= 128:
                error = self.apply(payload[position:])
                if error:
                    raise ValueError(f"Pen section error {error:#x}")
                info[kind] = 1
            position = end
            sections += 1
            if sections > 100:
                raise ValueError("Pen section count exceeds bound")
        if info[0xD0E4] == 1:
            info[0xD8C1] = 1
        if info[0x60] == 1 or info[0x64] == 1:
            info[0x81] = 1
