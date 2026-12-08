"""Private, bounded Android pow oracle; not redistributable implementation."""
import math
import struct
from unicorn import arm64_const as arm
from stock_acosf import StockAcosf


class StockPow(StockAcosf):
    def __init__(self, library):
        super().__init__(library)
        # Exact address in hash-pinned Android libm; stack needed unlike acosf.
        self.entry = 0x31ef0
        self.uc.mem_map(0x60000, 0x10000)
        self.stats = {'calls': 0, 'different_from_host': 0}

    def evaluate_power(self, xbits, ybits, fpcr=0, fpsr=0):
        x, y = (struct.unpack('<d', struct.pack('<Q', b))[0] for b in (xbits, ybits))
        if not (math.isfinite(x) and math.isfinite(y) and 0 <= x <= 1e20 and -16 <= y <= 16):
            raise ValueError('Unsupported pow oracle domain')
        if x == 0 and y < 0:
            raise ValueError('Unsupported zero to negative power')
        self.uc.reg_write(arm.UC_ARM64_REG_D0, xbits)
        self.uc.reg_write(arm.UC_ARM64_REG_D1, ybits)
        self.uc.reg_write(arm.UC_ARM64_REG_FPCR, fpcr)
        self.uc.reg_write(arm.UC_ARM64_REG_FPSR, fpsr)
        self.uc.reg_write(arm.UC_ARM64_REG_SP, 0x6fff0)
        self.uc.reg_write(arm.UC_ARM64_REG_LR, 0x50000)
        self.uc.emu_start(self.entry, 0x50000, count=10000, timeout=100000)
        if self.uc.reg_read(arm.UC_ARM64_REG_PC) != 0x50000:
            raise RuntimeError('Stock pow exceeded execution bound')
        bits = self.uc.reg_read(arm.UC_ARM64_REG_D0)
        value = struct.unpack('<d', struct.pack('<Q', bits))[0]
        if not math.isfinite(value):
            raise ValueError('Nonfinite stock pow output')
        host = struct.unpack('<Q', struct.pack('<d', math.pow(x, y)))[0]
        self.stats['calls'] += 1
        self.stats['different_from_host'] += int(bits != host)
        return bits, self.uc.reg_read(arm.UC_ARM64_REG_FPSR)

    def install(self, runtime):
        def callback(*unused):
            bits, status = self.evaluate_power(
                runtime.uc.reg_read(arm.UC_ARM64_REG_D0),
                runtime.uc.reg_read(arm.UC_ARM64_REG_D1),
                runtime.uc.reg_read(arm.UC_ARM64_REG_FPCR),
                runtime.uc.reg_read(arm.UC_ARM64_REG_FPSR))
            runtime.uc.reg_write(arm.UC_ARM64_REG_D0, bits)
            runtime.uc.reg_write(arm.UC_ARM64_REG_FPSR, status)
            return None
        runtime.callbacks['pow'] = callback
