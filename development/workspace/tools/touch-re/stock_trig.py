"""Bounded hash-pinned Android libm trig oracle, never a redistributed implementation."""
import math
import struct
from unicorn import arm64_const as arm
from stock_acosf import StockAcosf


def bits(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def value(raw):
    return struct.unpack('<d', struct.pack('<Q', raw))[0]


class StockTrig(StockAcosf):
    ENTRIES = {'asin': 0x14ce0, 'atan2': 0x150c0, 'atan': 0x1b634,
               'sincos': 0x21148, 'tan': 0x21a78, 'acos': 0x14688}

    def __init__(self, library):
        super().__init__(library)
        self.uc.mem_map(0x60000, 0x10000)
        self.stats = {'calls': {}, 'different_from_host': {}, 'first_differences': []}

    def evaluate_trig(self, name, arguments, fpcr=0, fpsr=0):
        if name not in self.ENTRIES or len(arguments) != (2 if name == 'atan2' else 1):
            raise ValueError('Unsupported trig call')
        args = tuple(value(x) for x in arguments)
        limit = 1. if name in ('asin', 'acos') else 1e4
        if any(not math.isfinite(x) or abs(x) > limit for x in args):
            raise ValueError('Unsupported trig domain')
        for i, raw in enumerate(arguments):
            self.uc.reg_write(getattr(arm, 'UC_ARM64_REG_D' + str(i)), raw)
        self.uc.reg_write(arm.UC_ARM64_REG_FPCR, fpcr)
        self.uc.reg_write(arm.UC_ARM64_REG_FPSR, fpsr)
        self.uc.reg_write(arm.UC_ARM64_REG_SP, 0x6fff0)
        self.uc.reg_write(arm.UC_ARM64_REG_LR, 0x50000)
        if name == 'sincos':
            self.uc.reg_write(arm.UC_ARM64_REG_X0, 0x60000)
            self.uc.reg_write(arm.UC_ARM64_REG_X1, 0x60008)
            self.uc.mem_write(0x60000, bytes([0xa5])*16)
        self.uc.emu_start(self.ENTRIES[name], 0x50000, count=20000, timeout=100000)
        if self.uc.reg_read(arm.UC_ARM64_REG_PC) != 0x50000:
            raise RuntimeError('Android trig oracle exceeded execution bound')
        outputs = (struct.unpack('<QQ', bytes(self.uc.mem_read(0x60000, 16)))
                   if name == 'sincos' else (self.uc.reg_read(arm.UC_ARM64_REG_D0),))
        if any(not math.isfinite(value(x)) for x in outputs):
            raise ValueError('Nonfinite trig result')
        host = ((bits(math.sin(args[0])), bits(math.cos(args[0]))) if name == 'sincos'
                else (bits(getattr(math, name)(*args)),))
        self.stats['calls'][name] = self.stats['calls'].get(name, 0) + 1
        if outputs != host:
            self.stats['different_from_host'][name] = self.stats['different_from_host'].get(name, 0) + 1
            if len(self.stats['first_differences']) < 16:
                self.stats['first_differences'].append(dict(name=name, arguments=arguments,
                                                          android=outputs, host=host))
        return outputs, self.uc.reg_read(arm.UC_ARM64_REG_FPSR)

    def install(self, runtime):
        def callback(name, *args):
            arguments = [runtime.uc.reg_read(arm.UC_ARM64_REG_D0)]
            if name == 'atan2':
                arguments.append(runtime.uc.reg_read(arm.UC_ARM64_REG_D1))
            result, status = self.evaluate_trig(name, arguments,
                runtime.uc.reg_read(arm.UC_ARM64_REG_FPCR), runtime.uc.reg_read(arm.UC_ARM64_REG_FPSR))
            if name == 'sincos':
                for ptr, raw in zip(args[:2], result):
                    runtime.uc.mem_write(ptr, struct.pack('<Q', raw))
            else:
                runtime.uc.reg_write(arm.UC_ARM64_REG_D0, result[0])
            runtime.uc.reg_write(arm.UC_ARM64_REG_FPSR, status)
            return None
        for name in self.ENTRIES:
            runtime.callbacks[name] = lambda *args, name=name: callback(name, *args)
