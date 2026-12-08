"""Private layout bridge for Reporter::FillTouchReport; logging omitted."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_report import report_fields


def calculate(r, destination, source, timestamp):
    raw = bytes(r.uc.mem_read(source, 24))
    status, geometry = report_fields(struct.unpack_from('<4f', raw), raw[20], raw[21])
    output = bytearray(r.uc.mem_read(destination, 32))
    struct.pack_into('<Q', output, 0, timestamp)
    output[8:10] = raw[16:18]
    output[10] = status
    struct.pack_into('<4i', output, 12, *geometry)
    output[28:30] = raw[18:20]
    r.uc.mem_write(destination, bytes(output))
    return status


def install_reference_touch_report(r):
    stats = dict(calls=0, states={})
    def replace(uc, address, size, unused):
        status = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X1),
                           uc.reg_read(arm.UC_ARM64_REG_X2),
                           uc.reg_read(arm.UC_ARM64_REG_X3))
        stats['calls'] += 1
        stats['states'][status] = stats['states'].get(status, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x392bf8, end=0x392bf8)
    return stats
