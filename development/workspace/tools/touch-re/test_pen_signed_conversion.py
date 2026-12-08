import random
import struct
import unittest

class SignedConversionTests(unittest.TestCase):
    def test_arm_fcvtzs_float32(self):
        from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
        from unicorn.arm64_const import UC_ARM64_REG_S0, UC_ARM64_REG_W0
        from pen_pressure_curve import signed_conversion
        uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        uc.mem_map(0x1000, 0x1000)
        # FCVTZS W0, S0: exact target instruction, including NaN and infinities.
        uc.mem_write(0x1000, struct.pack('<I', 0x1E380000))
        rng = random.Random(2026110981)
        words = [0, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000,
                 0x7F800001, 0xFFC00000, 0x4EFFFFFF, 0x4F000000,
                 0xCF000000, 0xCF000001, 0x7F7FFFFF, 0xFF7FFFFF]
        words.extend(rng.getrandbits(32) for _ in range(20000))
        for word in words:
            uc.reg_write(UC_ARM64_REG_S0, word)
            uc.emu_start(0x1000, 0x1004)
            expected = uc.reg_read(UC_ARM64_REG_W0)
            value = struct.unpack('<f', struct.pack('<I', word))[0]
            self.assertEqual(signed_conversion(value) & 0xFFFFFFFF, expected, hex(word))
