"""Minimal, fail-closed ARM64 runtime for this exact local stock library.

Loads ELF segments and relocations into Unicorn. Does not run ELF constructors
or Android services. Unimplemented imports abort; hooks are explicit. This is
research infrastructure, not a Bionic replacement or production touch driver.
APS2 format reference: Android bionic linker/linker_reloc_iterators.h.
"""
from collections import Counter
import hashlib
import io
import math
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn import arm64_const as arm

SHA256 = 'bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17'


def packed_relocations(data):
    """Decode Android APS2 signed-LEB groups into (offset, info, addend)."""
    if data[:4] != b'APS2':
        raise ValueError('Expected APS2')
    position = 4
    def signed():
        nonlocal position
        value = shift = 0
        while True:
            byte = data[position]
            position += 1
            value |= (byte & 127) << shift
            shift += 7
            if not byte & 128:
                return value - (1 << shift) if byte & 64 else value
            if shift > 70:
                raise ValueError('Oversized LEB')
    count, offset = signed(), signed()
    emitted = info = addend = 0
    while emitted < count:
        size, flags = signed(), signed()
        if size <= 0 or emitted + size > count:
            raise ValueError('Invalid APS2 group')
        delta = signed() if flags & 2 else None
        if flags & 1:
            info = signed()
        mode = flags & 12
        if mode == 12:
            addend += signed()
        elif mode != 8:
            addend = 0
        for _ in range(size):
            offset += delta if flags & 2 else signed()
            if not flags & 1:
                info = signed()
            if mode == 8:
                addend += signed()
            yield offset, info, addend
        emitted += size
    if position != len(data):
        raise ValueError('Trailing packed relocation bytes')


class StockRuntime:
    def __init__(self, library, *, heap_capacity_mib=32):
        if heap_capacity_mib not in (32, 64):
            raise ValueError('Supported bounded heap capacities are 32 and 64 MiB')
        data = Path(library).read_bytes()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError('Offsets only verified for the pristine 2023.501.541 library')
        self.elf = ELFFile(io.BytesIO(data))
        self.uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.uc.mem_map(0, 0x1000000)
        self.uc.mem_map(0x2000000, 0x2000000)
        if heap_capacity_mib == 64:
            # Separate overflow arena avoids TLS/import/stack mappings and
            # preserves every allocation address below the original bound.
            self.uc.mem_map(0x8000000, 0x2000000)
        self.uc.mem_map(0x5000000, 0x100000)
        self.uc.mem_map(0x6000000, 0x20000)
        for seg in self.elf.iter_segments():
            if seg['p_type'] == 'PT_LOAD':
                self.uc.mem_write(seg['p_vaddr'], seg.data())
        self.syms = list(self.elf.get_section_by_name('.dynsym').iter_symbols())
        self.symbols = {s.name: s['st_value'] for s in self.syms if s['st_shndx'] != 'SHN_UNDEF'}
        self.external, self.callbacks = {}, {}
        self.heap = 0x2000000
        self.heap_capacity_mib = heap_capacity_mib
        self.heap_used_bytes = 0
        self.stop = 0x601fff0
        self.hook_counts = Counter()
        self.relocation_counts = Counter()
        self.uc.reg_write(arm.UC_ARM64_REG_TPIDR_EL0, 0x5001000)
        self.write(0x5001028, '<Q', 0x123456789abcdef0)
        self._relocate()
        self.uc.hook_add(UC_HOOK_CODE, self._external_call, begin=0x6000000, end=0x601ffef)
        self.uc.hook_add(UC_HOOK_MEM_INVALID, self._invalid_memory)
        if 'g_EosTraceLoggingSeverity' in self.symbols:
            self.write(self.symbol('g_EosTraceLoggingSeverity'), '<I', 0)

    def symbol(self, name):
        return self.symbols[name]

    def alloc(self, size):
        if not 0 <= size <= 0x1000000:
            raise RuntimeError(f'Unexpected allocation {size}')
        address = self.heap
        extent = (max(size, 1) + 15) & ~15
        if address < 0x8000000 and address + extent > 0x4000000:
            if self.heap_capacity_mib == 64:
                address = 0x8000000
            else:
                raise RuntimeError('Emulator heap exhausted')
        if address + extent > 0xa000000:
            raise RuntimeError('Emulator heap exhausted')
        self.uc.mem_write(address, bytes(max(size, 1)))
        self.heap = address + extent
        self.heap_used_bytes += extent
        return address

    def write(self, address, fmt, *values):
        self.uc.mem_write(address, struct.pack(fmt, *values))

    def read(self, address, fmt):
        return struct.unpack(fmt, self.uc.mem_read(address, struct.calcsize(fmt)))

    def _external_address(self, name):
        if name not in self.external:
            self.external[name] = 0x6000000 + 64 * len(self.external)
        return self.external[name]

    def _relocate(self):
        relocs = list(packed_relocations(self.elf.get_section_by_name('.rela.dyn').data()))
        for rel in self.elf.get_section_by_name('.rela.plt').iter_relocations():
            relocs.append((rel['r_offset'], rel['r_info'], rel['r_addend']))
        for offset, info, addend in relocs:
            kind, index = info & 0xffffffff, info >> 32
            self.relocation_counts[kind] += 1
            if kind == 1027:  # RELATIVE; ELF base zero
                value = addend
            elif kind in (257, 1025, 1026):
                s = self.syms[index]
                value = (self._external_address(s.name) if s['st_shndx'] == 'SHN_UNDEF'
                         else s['st_value']) + addend
            elif kind == 0:
                continue
            else:
                raise ValueError(f'Unsupported relocation {kind}')
            self.write(offset, '<Q', value & 0xffffffffffffffff)
        # RELR entries add load bias to existing words; at ELF base zero this
        # changes no bytes. Decode them anyway to validate their mapped ranges.
        cursor = 0
        for (entry,) in struct.iter_unpack('<Q', self.elf.get_section_by_name('.relr.dyn').data()):
            if entry & 1:
                addresses = [cursor + bit * 8 for bit in range(63) if entry & (2 << bit)]
                cursor += 63 * 8
            else:
                addresses = [entry]
                cursor = entry + 8
            for address in addresses:
                self.read(address, '<Q')
                self.relocation_counts['RELR'] += 1

    def call(self, address, *args, count=10000000, timeout_us=5000000, stop_at=None):
        """Execute to return, or an explicitly requested research boundary.

        stop_at is a partial execution, not proof the called function completed.
        A subsequent call resets SP/LR; this does not resume the partial stack.
        """
        if isinstance(address, str):
            address = self.symbol(address)
        if len(args) > 8:
            raise ValueError('Only register arguments supported')
        for i, value in enumerate(args):
            self.uc.reg_write(getattr(arm, f'UC_ARM64_REG_X{i}'), value)
        self.uc.reg_write(arm.UC_ARM64_REG_SP, 0x50ff000)
        self.uc.reg_write(arm.UC_ARM64_REG_LR, self.stop)
        try:
            self.uc.emu_start(address, self.stop if stop_at is None else stop_at,
                              timeout=timeout_us, count=count)
        except (UcError, RuntimeError, ValueError, OverflowError) as error:
            pc = self.uc.reg_read(arm.UC_ARM64_REG_PC)
            lr = self.uc.reg_read(arm.UC_ARM64_REG_LR)
            raise RuntimeError(f'{error}; PC={pc:#x}, LR={lr:#x}, entry={address:#x}') from error
        if self.uc.reg_read(arm.UC_ARM64_REG_PC) != (self.stop if stop_at is None else stop_at):
            raise RuntimeError(f'Instruction/time limit at {self.uc.reg_read(arm.UC_ARM64_REG_PC):#x}')
        return self.uc.reg_read(arm.UC_ARM64_REG_X0)

    def _invalid_memory(self, uc, access, address, size, value, user):
        raise RuntimeError(f'Unmapped memory access {access} at {address:#x}, size={size}')

    def _external_call(self, uc, address, size, user):
        name = next((n for n, a in self.external.items() if a == address), None)
        if name is None:
            raise RuntimeError(f'Unknown external stub {address:#x}')
        self.hook_counts[name] += 1
        args = [uc.reg_read(getattr(arm, f'UC_ARM64_REG_X{i}')) for i in range(8)]
        if name in self.callbacks:
            result = self.callbacks[name](*args)
        elif name in ('malloc', '_Znwm', '_Znam'):
            result = self.alloc(args[0])
        elif name in ('free', '_ZdlPv', '_ZdaPv', '__cxa_atexit', '__cxa_finalize'):
            result = 0  # lifetime retained within the bounded experiment
        elif name == '__cxa_guard_acquire':
            result = int(self.read(args[0], '<B')[0] == 0)
        elif name == '__cxa_guard_release':
            self.write(args[0], '<B', 1)
            result = 0
        elif name in ('memset', '__memset_chk', 'memcpy', '__memcpy_chk', 'memmove'):
            dest, src, length = args[:3]
            if length > 0x1000000:
                raise RuntimeError(f'Unexpected {name} length {length}')
            if name.endswith('_chk') and length > args[3]:
                raise RuntimeError(f'{name} bounds violation')
            if length:
                data = bytes([src & 255]) * length if 'memset' in name else bytes(uc.mem_read(src, length))
                uc.mem_write(dest, data)
            result = dest
        elif name in ('atan', 'tan', 'asin', 'acos', 'log2', 'atanf', 'acosf', 'expf'):
            single = name.endswith('f')
            fmt, reg = ('<f', arm.UC_ARM64_REG_S0) if single else ('<d', arm.UC_ARM64_REG_D0)
            bits = uc.reg_read(reg)
            value = struct.unpack(fmt, bits.to_bytes(struct.calcsize(fmt), 'little'))[0]
            fn = name[:-1] if single else name
            try:
                value = getattr(math, fn)(value)
            except (ValueError, OverflowError) as error:
                raise RuntimeError(f'Unmodeled {name} input {value!r}; '
                                   f'LR={uc.reg_read(arm.UC_ARM64_REG_LR):#x}: {error}') from error
            uc.reg_write(reg, int.from_bytes(struct.pack(fmt, value), 'little'))
            result = None
        else:
            raise RuntimeError(f'Unimplemented import {name}, LR={uc.reg_read(arm.UC_ARM64_REG_LR):#x}')
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, result & 0xffffffffffffffff)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
