"""Private initialized-data replay runtime without ELF loading or emulation."""
import hashlib
import json
import struct
import zipfile
from pen_data_memory import DataMemory
from pen_decision_program import DecisionProgram
from pen_registers import arm64_const as arm


class FixtureRuntime:
    def __init__(self, path):
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            if manifest['format'] != 'duo2-private-pen-data-v1':
                raise ValueError('Unsupported private fixture format')
            regions = []
            for region in manifest['regions']:
                data = archive.read(region['file'])
                if len(data) != region['size'] or hashlib.sha256(data).hexdigest() != region['sha256']:
                    raise ValueError('Fixture memory checksum mismatch')
                regions.append((region['start'], data))
            programs = archive.read('programs.json')
            if hashlib.sha256(programs).hexdigest() != manifest['programs_sha256']:
                raise ValueError('Fixture program checksum mismatch')
        self.programs = {int(key): DecisionProgram(value['operations'], dict(value['constants']))
                         for key, value in json.loads(programs).items()}
        self.uc = DataMemory(regions, {arm.UC_ARM64_REG_SP: 0x50FF000})
        self.manifest = manifest
        self.symbols = manifest['symbols']
        self.external = manifest['external']
        self.heap = manifest['heap']
        self.heap_used_bytes = manifest['heap_used_bytes']
        self.heap_capacity_mib = manifest['heap_capacity_mib']
        self.callbacks = {}

    def symbol(self, name):
        return self.symbols[name]

    def _external_address(self, name):
        return self.external[name]

    def read(self, address, fmt):
        return struct.unpack(fmt, self.uc.mem_read(address, struct.calcsize(fmt)))

    def write(self, address, fmt, *values):
        self.uc.mem_write(address, struct.pack(fmt, *values))

    def alloc(self, size):
        if not 0 <= size <= 0x1000000:
            raise ValueError('Unexpected allocation size')
        address = self.heap
        extent = (max(size, 1) + 15) & ~15
        if address < 0x8000000 and address + extent > 0x4000000:
            if self.heap_capacity_mib != 64:
                raise ValueError('Data heap exhausted')
            address = 0x8000000
        if address + extent > 0xA000000:
            raise ValueError('Data heap exhausted')
        self.uc.mem_write(address, bytes(max(size, 1)))
        self.heap = address + extent
        self.heap_used_bytes += extent
        return address
