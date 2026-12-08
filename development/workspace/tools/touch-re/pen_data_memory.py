"""Bounded data-only memory adapter. No instruction execution or hooks."""


class DataMemory:
    def __init__(self, regions, registers=None):
        self.regions = []
        self.registers = dict(registers or {})
        for start, data in sorted(regions):
            if not isinstance(start, int) or start < 0 or not data:
                raise ValueError('Invalid memory region')
            if self.regions and self.regions[-1][0] + len(self.regions[-1][1]) > start:
                raise ValueError('Overlapping memory regions')
            self.regions.append((start, bytearray(data)))

    def _locate(self, address, size):
        if not isinstance(size, int) or size < 0:
            raise ValueError('Invalid memory access size')
        for start, data in self.regions:
            if start <= address and address + size <= start + len(data):
                return data, address - start
        raise ValueError(f'Access outside data regions: {address:#x}+{size:#x}')

    def mem_read(self, address, size):
        data, offset = self._locate(address, size)
        return bytes(data[offset:offset + size])

    def mem_write(self, address, value):
        value = bytes(value)
        data, offset = self._locate(address, len(value))
        data[offset:offset + len(value)] = value

    def reg_read(self, register):
        if register not in self.registers:
            raise ValueError(f'Uninitialized adapter register: {register}')
        return self.registers[register]

    def reg_write(self, register, value):
        self.registers[register] = value
