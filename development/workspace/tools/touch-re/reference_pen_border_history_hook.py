import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_border_history import reset, trigger, handle, update, history, new_position

ADDRESSES = (0x69CE60, 0x69CE7C, 0x69CF1C, 0x69CF78, 0x69CFD0, 0x69D264)


def run_border_history(r, address, args, fp):
    obj = args[0]
    data = bytearray(r.uc.mem_read(obj, 0x30))
    result = None
    returned = None
    defaults = bytes(r.uc.mem_read(0x12A678, 8))
    if address == 0x69CE60:
        reset(data, defaults)
    elif address == 0x69CE7C:
        result = trigger(
            data,
            bytes(r.uc.mem_read(args[1], 0x408)),
            bytes(r.uc.mem_read(args[2], 0x128)),
            args[3] & 0xFFFFFFFF,
            args[4],
            args[5],
        )
    elif address == 0x69CF1C:
        output = bytearray(r.uc.mem_read(args[1], 0x128))
        auxiliary = bytearray(r.uc.mem_read(args[2], 0xE78))
        scenario = bytearray(r.uc.mem_read(args[3], 8))
        handle(
            output, auxiliary, scenario, args[4] & 0xFFFFFFFF, r.read(0x2A3A14, "<3I")
        )
        for pointer, value in (
            (args[1], output),
            (args[2], auxiliary),
            (args[3], scenario),
        ):
            r.uc.mem_write(pointer, bytes(value))
    elif address == 0x69CF78:
        update(data, struct.pack("<4Q", *fp))
    elif address == 0x69CFD0:
        new_position(
            data, bytes(r.uc.mem_read(args[1], 0xE78)), args[2] & 0xFFFFFFFF, defaults
        )
    elif address == 0x69D264:
        returned = struct.unpack("<4Q", history(data, args[1] & 0xFFFFFFFF))
    r.uc.mem_write(obj, bytes(data))
    return result, returned


def install_reference_pen_border_history(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [
            uc.reg_read(reg)
            for reg in (
                arm.UC_ARM64_REG_X0,
                arm.UC_ARM64_REG_X1,
                arm.UC_ARM64_REG_X2,
                arm.UC_ARM64_REG_X3,
                arm.UC_ARM64_REG_X4,
                arm.UC_ARM64_REG_X5,
            )
        ]
        fp = [
            uc.reg_read(reg)
            for reg in (
                arm.UC_ARM64_REG_D0,
                arm.UC_ARM64_REG_D1,
                arm.UC_ARM64_REG_D2,
                arm.UC_ARM64_REG_D3,
            )
        ]
        result, returned = run_border_history(r, address, args, fp)
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
        if returned is not None:
            for reg, value in zip(
                (
                    arm.UC_ARM64_REG_D0,
                    arm.UC_ARM64_REG_D1,
                    arm.UC_ARM64_REG_D2,
                    arm.UC_ARM64_REG_D3,
                ),
                returned,
            ):
                uc.reg_write(reg, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in ADDRESSES:
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
