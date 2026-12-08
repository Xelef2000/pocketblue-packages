import unittest
from pen_data_memory import DataMemory


class DataMemoryTests(unittest.TestCase):
    def test_region_bounds_and_copy(self):
        source = bytearray(b'abcdef')
        memory = DataMemory([(100, source), (110, b'xyz')])
        source[0] = 0
        memory.mem_write(101, b'12')
        self.assertEqual(memory.mem_read(100, 6), b'a12def')
        for address, size in [(99, 1), (105, 2), (106, 4), (109, 2), (110, -1)]:
            with self.assertRaises(ValueError):
                memory.mem_read(address, size)
        with self.assertRaises(ValueError):
            memory.mem_write(112, b'overflow')
        self.assertEqual(memory.mem_read(110, 3), b'xyz')

    def test_overlap_and_missing_register(self):
        with self.assertRaises(ValueError):
            DataMemory([(100, b'ab'), (101, b'cd')])
        memory = DataMemory([(100, b'a')], {1: 42})
        self.assertEqual(memory.reg_read(1), 42)
        with self.assertRaises(ValueError):
            memory.reg_read(2)
        memory.reg_write(2, 10)
        self.assertEqual(memory.reg_read(2), 10)
        self.assertFalse(hasattr(memory, 'emu_start'))
        self.assertFalse(hasattr(memory, 'hook_add'))


if __name__ == '__main__':
    unittest.main()
