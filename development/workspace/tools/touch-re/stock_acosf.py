"""Execute only acosf from the locally extracted, hash-pinned Android libm.

This leaf routine needs no imports/relocations on the pinned build. Its machine
code, FPCR and FPSR semantics are retained; no clamping or Python domain fallback.
The binary stays private. This is an oracle, not redistributable driver code.
"""
import hashlib
import io
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn import arm64_const as arm

LIBM_SHA256 = '021563c4554561098e8d97d8dc297bcc64ce7e141f7384e1550dc1d1fafc6e98'


class StockAcosf:
    def __init__(self, library):
        data = Path(library).read_bytes()
        if hashlib.sha256(data).hexdigest() != LIBM_SHA256:
            raise ValueError('Unverified Android libm')
        elf = ELFFile(io.BytesIO(data))
        self.uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.uc.mem_map(0, 0x40000)
        self.uc.mem_map(0x50000, 0x1000)
        for segment in elf.iter_segments():
            if segment['p_type'] == 'PT_LOAD':
                self.uc.mem_write(segment['p_vaddr'], segment.data())
        self.entry = elf.get_section_by_name('.dynsym').get_symbol_by_name('acosf')[0]['st_value']

    def evaluate(self, bits, fpcr=0, fpsr=0):
        self.uc.reg_write(arm.UC_ARM64_REG_S0, bits)
        self.uc.reg_write(arm.UC_ARM64_REG_FPCR, fpcr)
        self.uc.reg_write(arm.UC_ARM64_REG_FPSR, fpsr)
        self.uc.reg_write(arm.UC_ARM64_REG_LR, 0x50000)
        self.uc.emu_start(self.entry, 0x50000, count=1000, timeout=100000)
        if self.uc.reg_read(arm.UC_ARM64_REG_PC) != 0x50000:
            raise RuntimeError('Stock acosf exceeded bound')
        return (self.uc.reg_read(arm.UC_ARM64_REG_S0),
                self.uc.reg_read(arm.UC_ARM64_REG_FPSR))

    def install(self, runtime):
        def callback(*unused):
            bits, status = self.evaluate(
                runtime.uc.reg_read(arm.UC_ARM64_REG_S0),
                runtime.uc.reg_read(arm.UC_ARM64_REG_FPCR),
                runtime.uc.reg_read(arm.UC_ARM64_REG_FPSR))
            runtime.uc.reg_write(arm.UC_ARM64_REG_S0, bits)
            runtime.uc.reg_write(arm.UC_ARM64_REG_FPSR, status)
            return None
        runtime.callbacks['acosf'] = callback
