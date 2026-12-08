"""Offline comparison of the complete native position coordinator."""
import struct

class CalibrationView:
    """Read-only prospective vendor/profile selection; never mutates the oracle."""
    def __init__(self, runtime, address, data):
        self.runtime, self.address, self.data = runtime, address, data
        self.uc = self
    def mem_read(self, address, size):
        result = bytearray(self.runtime.uc.mem_read(address, size))
        lo, hi = max(address, self.address), min(address + size, self.address + len(self.data))
        if lo < hi:
            result[lo-address:hi-address] = self.data[lo-self.address:hi-self.address]
        return bytes(result)
    def read(self, address, fmt):
        return struct.unpack(fmt, self.mem_read(address, struct.calcsize(fmt)))

def replacement(ink_query, compare):
    import reference_pen_position_flow_hook as reference
    original = reference.make_position_flow
    def make(runtime):
        allocations = []
        allocate = runtime.alloc
        def alloc(size):
            address = allocate(size)
            allocations.append((size, address))
            return address
        runtime.alloc = alloc
        try:
            oracle = original(runtime)
        finally:
            runtime.alloc = allocate
        if [size for size, _ in allocations] != [0x1000, 40]:
            raise ValueError('unexpected position scratch allocation layout')
        ink_scratch, scratch = [address for _, address in allocations]
        def run(obj, out, source):
            r = runtime
            get = lambda p, fmt: r.read(p, fmt)[0]
            original_data = bytes(r.uc.mem_read(obj, 0xd70))
            data = bytearray(original_data)
            vendor = get(source+0x2c8, '<B')
            index = 1 if vendor in (8, 9, 0x29) else 2 if vendor == 0x10 else 3 if vendor == 0x13 else 0
            mode = get(source+0x2b0, '<B')
            process = 1 if mode in (1, 2) else 0 if mode in (0, 5) else 3
            profile = get(obj, '<Q') + index*300 + 4
            struct.pack_into('<I', data, 8, index)
            struct.pack_into('<Q', data, 0x10, profile)
            struct.pack_into('<I', data, 0x18, get(0x59530+index*4, '<I'))
            data[0x1c] = get(0x2a36e8+index, '<B')
            struct.pack_into('<I', data, 0x20, get(0x59d20+index*4, '<I'))
            struct.pack_into('<I', data, 0xf0, process)
            raw = get(source+0x290, '<Q')
            q = ink_query(CalibrationView(r, obj, data), ink_scratch, obj, source, scratch, scratch+8, out, raw, get(source+0x3ee, '<B'), get(source+0x3ef, '<B'))
            geometry = get(obj+0x108, '<Q')
            seam = get(obj+0x118, '<Q')
            thresholds = get(obj+0x58, '<Q') + get(source+0x2b7, '<B')*8 + (0x6c if get(obj+0xdc, '<I') else 0x84)
            q.update(op='position', data=original_data.hex(), position_scratch=bytes(r.uc.mem_read(scratch,40)).hex(),
                vendor_shift=list(r.read(0x2a36e8,'<4B')), vendor_gain=list(r.read(0x59530,'<4I')), vendor_tolerance=list(r.read(0x59d20,'<4I')),
                active_thresholds=list(r.read(thresholds,'<2I')),
                region_enabled=[bool(v) for v in r.read(get(obj+0x258,'<Q'),'<2B')], region_width=list(r.read(geometry+0x18,'<2I')),
                boundary_enabled=bool(get(get(obj+0x50,'<Q')+0xcd,'<B')),
                boundary_offsets=[list(r.read(get(0xc2e398,'<Q')+a*16,'<4I')) for a in range(2)],
                seam_enabled=bool(get(seam+0x34,'<B')), seam_limits=list(r.read(seam+8,'<4I')),
                seam_curves=[list(r.read(seam+0x20+a*8,'<2I')) for a in range(2)], seam_exponent=get(seam+0x30,'<I'),
                tip_coefficients=[*r.read(profile+0x50,'<3I'), *r.read(profile+0x60,'<2I')])
            error = None
            try:
                oracle(obj,out,source)
            except ValueError as e:
                error = str(e)
            expected = dict(ok=dict(data=bytes(r.uc.mem_read(obj,0xd70)).hex(),source=bytes(r.uc.mem_read(source,0x408)).hex(),raw=bytes(r.uc.mem_read(raw,0x600)).hex(),out=bytes(r.uc.mem_read(out,0x128)).hex(),scratch=bytes(r.uc.mem_read(ink_scratch,0x1000)).hex(),position_scratch=bytes(r.uc.mem_read(scratch,40)).hex(),database=list(r.uc.mem_read(get(0xc2e238,'<Q'),len(q['database']))),error=error))
            compare(q, expected, 'position_flow')
        return run
    return [(original, make)]
