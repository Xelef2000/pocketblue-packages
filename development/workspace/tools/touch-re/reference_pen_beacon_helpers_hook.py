from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_beacon_helpers import prepare_beacon, handle_beacon, copy_beacon
from pen_antenna_region import region_index


def run_beacon_helper(r, address, obj, target, source, process=0):
    if address == 0x68296C:
        cfg = r.read(obj + 8, "<Q")[0]
        axis = r.read(cfg + 0x44, "<I")[0]
        if axis not in (0, 1):
            raise ValueError("unbounded beacon axis")
        counts = r.read(r.read(0xC2E258, "<Q")[0], "<2H")
        if max(counts) > 256:
            raise ValueError("unbounded beacon topology")
        pointers = r.read(r.read(0xC2E970, "<Q")[0], "<2Q")
        regions = [
            list(r.uc.mem_read(ptr, n)) if n else [] for ptr, n in zip(pointers, counts)
        ]
        incoming = bytes(r.uc.mem_read(source, 0x1348))
        region = region_index(axis, incoming[0x12E0 + axis], counts, regions)
        result = bytearray(r.uc.mem_read(target, 0x448))
        prepare_beacon(
            bytes(r.uc.mem_read(obj, 0x169A)),
            incoming,
            bytes(r.uc.mem_read(process, 0x180)),
            result,
            region,
            obj,
            source,
        )
        r.uc.mem_write(target, bytes(result))
    elif address == 0x682B70:
        data = bytearray(r.uc.mem_read(obj, 0x169A))
        output = bytearray(r.uc.mem_read(target, 0x180))
        handle_beacon(data, output, bytes(r.uc.mem_read(source, 0x128)))
        r.uc.mem_write(obj, bytes(data))
        r.uc.mem_write(target, bytes(output))
    elif address == 0x663508:
        result = bytearray(r.uc.mem_read(target, 16))
        copy_beacon(bytes(r.uc.mem_read(source, 0x1348)), result)
        r.uc.mem_write(target, bytes(result))
    else:
        raise ValueError("unknown beacon helper")


def install_reference_pen_beacon_helpers(r):
    stats = dict(calls=0, prepare=0, handle=0, copy=0)
    names = {0x68296C: "prepare", 0x682B70: "handle", 0x663508: "copy"}

    def replace(uc, address, size, unused):
        run_beacon_helper(
            r,
            address,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(4)),
        )
        stats["calls"] += 1
        stats[names[address]] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in names:
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
