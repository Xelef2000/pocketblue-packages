#!/usr/bin/env python3
"""Execute selected stock touch routines in an isolated ARM64 emulator.

Research only: requires the user's exact stock library and Unicorn. No Android
services, device access, ELF constructors or proprietary code redistribution.
The radius-only API takes caller-supplied bounds. The detector API runs CCL,
merging, border flags, radius and optional padding, but omits classification,
tracking history and actual padding gating. This is NOT a full stock replay.
"""
import hashlib
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC


class RadiusOracle:
    def __init__(self, library):
        data = Path(library).read_bytes()
        if hashlib.sha256(data).hexdigest() != 'bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17':
            raise ValueError('Unrecognized stock binary; offsets not verified')
        self.uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.uc.mem_map(0, 0x1000000)
        self.uc.mem_map(0x2000000, 0x100000)
        phoff = struct.unpack_from('<Q', data, 32)[0]
        size, count = struct.unpack_from('<HH', data, 54)
        for i in range(count):
            typ, _, off, va, _, fs, _, _ = struct.unpack_from('<IIQQQQQQ', data, phoff+i*size)
            if typ == 1:
                self.uc.mem_write(va, data[off:off+fs])
        self.obj, self.blob, self.heat, self.cfg = 0x2000000, 0x2040000, 0x2050000, 0x2070000
        self.write(self.obj+0x16524, '<HH', 21, 30)
        self.write(self.obj+0x165d0, '<ff', 117.67/29, 81.15/20)
        self.write(self.obj+0x19600, '<Q', self.cfg)
        # Pointer used by SetBlobOnBorderFlags for an additional near-edge flag.
        self.write(self.obj+0x16618, '<Q', self.cfg+0x100)
        cfg = self.uc.mem_read(0xc59d94+0xef4+0xeac, 8)
        self.uc.mem_write(self.cfg, bytes(cfg))
        step = struct.unpack('<f', struct.pack('<I', 0x3b11835d))[0]
        intercept = struct.unpack('<f', struct.pack('<I', 0x3f19999a))[0]
        # SetBlobRadius reads only signal pixels inside caller-selected bounds.
        self.write(self.obj+0xc590, '<256f', *[1-(intercept+i*step) for i in range(256)])
        self.write(self.obj+0x16608, '<Q', 0xc59d94+0xef4+0xe9c)
        self.write(self.obj+0xc570, '<Q', 0xc59d94+0xc94+0xc)
        padding_ratio = struct.unpack('<H', self.uc.mem_read(0xc59d94+0xc94+8, 2))[0]*.01
        self.write(self.obj+0xc580, '<f', padding_ratio)
        # Select the non-virtual-touchpad path for isolated physical contacts.
        self.write(self.obj+0x16534, '<B', 1)
        # Neighborhood deltas initialized by TouchDetection::Init, 0x5d9388.
        for offset, fmt, value in ((0, '<B', 255), (4, '<B', 255),
                                   (5, '<H', 65535), (8, '<B', 1),
                                   (12, '<B', 1), (1, '<H', 256),
                                   (9, '<H', 256), (13, '<H', 0xff01)):
            self.write(self.obj+0xf3cc+offset, fmt, value)
        # Resolve only the explicitly audited CCL calls, in emulator memory.
        for plt, target in ((0xc2a7a0, 0x5e3fa4), (0xc2a8e0, 0x5e4584),
                            (0xc2a8f0, 0x5e47f8), (0xc2a7b0, 0x5e444c)):
            self.write(plt, '<I', 0x14000000 | (((target-plt)//4) & 0x3ffffff))
        def memset(uc, address, size, user):
            dest = uc.reg_read(UC_ARM64_REG_X0)
            value = uc.reg_read(UC_ARM64_REG_X1) & 255
            count = uc.reg_read(UC_ARM64_REG_X2)
            if count > 0x20000:
                raise RuntimeError('Unexpected memset size')
            uc.mem_write(dest, bytes([value])*count)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        self.uc.hook_add(UC_HOOK_CODE, memset, begin=0xc28330, end=0xc28330)

    def write(self, address, fmt, *values):
        self.uc.mem_write(address, struct.pack(fmt, *values))

    def call(self, address, *args):
        for register, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3), args):
            self.uc.reg_write(register, value)
        self.uc.reg_write(UC_ARM64_REG_SP, 0x20ff000)
        self.uc.reg_write(UC_ARM64_REG_LR, 0x20fe000)
        self.uc.emu_start(address, 0x20fe000, timeout=100000, count=1000000)
        if self.uc.reg_read(UC_ARM64_REG_PC) != 0x20fe000:
            raise RuntimeError('Stock routine exceeded execution limit')

    def radius(self, matrix, bounds):
        self.uc.mem_write(self.blob, bytes(0xb0))
        for y, row in enumerate(matrix):
            self.uc.mem_write(self.heat+y*288, row.tobytes())
        xmin, ymin, xmax, ymax = bounds
        self.write(self.blob+0x30, '<4H', xmin, ymin, xmax, ymax)
        self.write(self.blob+0x24, '<2f', (xmin+xmax)/2, (ymin+ymax)/2)
        self.write(self.blob+0x2c, '<f', 4.5)
        self.call(0x5dbb4c, self.obj, self.blob)
        border = struct.unpack('<I', self.uc.mem_read(self.blob+0x44, 4))[0]
        self.call(0x5dbca4, self.obj, self.heat, self.blob)
        radius = struct.unpack('<f', self.uc.mem_read(self.blob+0x2c, 4))[0]
        return radius, border

    def detect(self, matrix, padding=False):
        """Run stock CCL and radius, excluding classification/tracking/padding."""
        for y, row in enumerate(matrix):
            self.uc.mem_write(self.obj+y*288, row.tobytes())
            self.uc.mem_write(self.heat+y*288, row.tobytes())
        ccl = 0x2080000
        self.uc.mem_write(ccl, bytes(0x60))
        self.call(0x5db460, self.obj)
        self.call(0x5db4d4, self.obj, ccl)
        self.write(ccl, '<Q', self.heat)
        self.call(0x5db5cc, self.obj, ccl)
        if self.uc.reg_read(UC_ARM64_REG_X0) != 0:
            raise RuntimeError('Stock CCL failed')
        self.call(0x5db720, self.obj, ccl)
        count = struct.unpack('<h', self.uc.mem_read(ccl+0x3c, 2))[0]+1
        if not 0 <= count <= 48:
            raise RuntimeError('Unexpected blob count')
        blobs = []
        for i in range(count):
            blob = self.obj+0xca58+i*0xb0
            mass, _, mx, my = struct.unpack('<4f', self.uc.mem_read(blob, 16))
            if mass <= 0:
                continue
            self.write(blob+0x24, '<2f', mx/mass, my/mass)
            self.write(blob+0x2c, '<f', 4.5)
            self.call(0x5dbb4c, self.obj, blob)
            self.call(0x5dbca4, self.obj, self.heat, blob)
            radius = struct.unpack('<f', self.uc.mem_read(blob+0x2c, 4))[0]
            x, y = mx/mass, my/mass
            if padding:
                # Unconditionally exercise refinement as a diagnostic. Actual
                # Android track-state gating is deliberately not claimed here.
                track = 0x2090000
                self.uc.mem_write(track, bytes(0x260))
                self.write(track, '<2f', x, y)
                self.call(0x5e28c0, self.obj, blob, track, self.heat)
                x, y = struct.unpack('<2f', self.uc.mem_read(track, 8))
            blobs.append((y, x, radius))
        return blobs


if __name__ == '__main__':
    import argparse
    import numpy as np
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    args = parser.parse_args()
    oracle = RadiusOracle(args.library)
    for code in (80, 100, 120):
        matrix = np.full((21, 30), 180, dtype=np.uint8)
        matrix[8:12, 12:16] = code
        for padding in (False, True):
            result = oracle.detect(matrix, padding=padding)
            assert len(result) == 1, result
            np.testing.assert_allclose(result[0][:2], (9.5, 13.5), atol=1e-4)
            np.testing.assert_allclose(result[0][2], 117.67/29*2*.85, atol=1e-4)
    matrix[:] = 180
    matrix[18:21, 27:30] = 100
    result = oracle.detect(matrix)
    np.testing.assert_allclose(result[0], (19, 28, 4.5), atol=1e-4)
    matrix[:] = 180
    assert oracle.detect(matrix) == []
    print('PASS: isolated rectangle, three amplitudes, padding symmetry, corner radius, empty frame')
