import base64
import copy
import hashlib
import struct
import unittest

from pen_voltage_fixture import STATE_ADDRESS, install, validate


class Runtime:
    def __init__(self):
        self.uc = self
        self.memory = bytearray(65536)
        self.obj = 0x530 + 0xcb8
        self.mem_write(self.obj + 0x6c, struct.pack('<ff', .998, 500.))

    def symbol(self, name):
        return 0x4000

    def mem_read(self, address, size):
        return bytes(self.memory[address:address + size])

    def mem_write(self, address, data):
        self.memory[address:address + len(data)] = data

    def read(self, address, fmt):
        return struct.unpack(fmt, self.mem_read(address, struct.calcsize(fmt)))


class VoltageFixtureTests(unittest.TestCase):
    def setUp(self):
        self.runtime = Runtime()
        recent = bytearray(0x11c)
        struct.pack_into('<I', recent, 0, 42)
        struct.pack_into('<IHBBB', recent, 0x14, 0x4157, 2, 1, 0, 1)
        recent[0x25] = 1
        struct.pack_into('<f', recent, 0x26, .75)
        storage = bytes(recent[0x14:0x14 + 241])
        self.raw = struct.pack('<IIfIfff', 42, 12345, 375., 9876, .998, 500., .75)
        self.snapshot = dict(library_sha256='library',
            config_sha256=hashlib.sha256(self.runtime.mem_read(0x4000, 41088)).hexdigest(),
            pen_history=dict(recent_db_hex=recent.hex(),
                storage_key_1_base64=base64.b64encode(storage).decode(),
                storage_key_1_sha256=hashlib.sha256(storage).hexdigest()),
            algorithm_controls=dict(pen_voltage_average_state=dict(elf_address=STATE_ADDRESS, hex=self.raw.hex())))

    def test_exact_scalar_copy_once_after_identity(self):
        r = self.runtime
        result, step = install(r, 0, self.snapshot, 'library')
        step()
        self.assertEqual(result['applications'], 0)
        r.mem_write(r.obj + 0x5c, struct.pack('<I', 42))
        step()
        self.assertEqual(r.mem_read(r.obj + 0x64, 8), self.raw[8:16])
        self.assertEqual(r.mem_read(r.obj + 0x74, 4), self.raw[24:28])
        self.assertEqual(r.mem_read(r.obj + 0x60, 4), bytes(4))
        r.mem_write(r.obj + 0x64, bytes(4))
        step()
        self.assertEqual(r.mem_read(r.obj + 0x64, 4), bytes(4))
        self.assertEqual(result['applications'], 1)

    def test_validation_before_mutation(self):
        bad = copy.deepcopy(self.snapshot)
        bad['algorithm_controls']['pen_voltage_average_state']['elf_address'] += 1
        with self.assertRaises(ValueError):
            validate(bad, 'library')
        with self.assertRaises(ValueError):
            validate(self.snapshot, 'wrong-library')
        self.runtime.mem_write(self.runtime.obj + 0x6c, struct.pack('<f', .9))
        before = bytes(self.runtime.memory)
        with self.assertRaises(ValueError):
            install(self.runtime, 0, self.snapshot, 'library')
        self.assertEqual(bytes(self.runtime.memory), before)
