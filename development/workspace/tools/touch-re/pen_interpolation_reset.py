"""Explicit reset events for the owned interpolation state and pending queue."""

from pen_interpolation_flow import InterpolationFlow


class PersistentInterpolation(InterpolationFlow):
    def reset_buffers(self):
        self.freed = list(self.pending)
        self.pending = []
        self.data[0x20:0x48] = bytes(0x28)
        self.put(0x9A, "H", 0)
        self.put(0xA5, "2B", 0, 0)
        self.put(0xA0, "I", 1)

    def reset_mode(self):
        self.data[0x114] = 1
        self.data[0xB0:0xC0] = b"\xff" * 16
        self.put(0x100, "2I", 2, 2)
        self.put(0xA8, "2i", 0, 0)
        self.put(0xE0, "2I", 10, 10)
        self.put(0xC0, "2i", 0, 0)

    def reset_angles(self, full):
        self.clear_angles()
        if full:
            self.put(0xB0, "H", 65535)
            self.put(0xB8, "H", 65535)
