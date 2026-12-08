#!/usr/bin/env python3
"""Exercise stock ParseFullFrame in isolation, not the full Android pipeline.

Uses the existing hash-checked ARM64 oracle. Supplies a synthetic, initialized
configuration singleton and HeatSection; does not execute ELF constructors,
access hardware, or initialize the service. All writes are emulator memory.
"""
import argparse
import importlib.util
from pathlib import Path
import struct

from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location(
        "stock_radius_oracle", root / "scripts/d6-stock-radius-oracle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    oracle = module.RadiusOracle(args.library)
    # GOT slots observed in ParseFullFrame, ELF virtual addresses for this hash.
    oracle.write(0xc2df88, "<Q", 0x20d0000)
    oracle.write(0x20d0000, "<Q", 1)  # singleton guard already initialized
    oracle.write(0xc2df90, "<Q", 0x20d0010)
    oracle.write(0x20d0010, "<Q", 0xc59d94)  # stored Zeta project record
    oracle.write(0xc2df98, "<Q", 0x20d0020)
    oracle.write(0x20d0020, "<I", 0)  # suppress logging calls on rejected input
    section, result = 0x20b0000, 0x20c0000
    payload = bytes(i % 256 for i in range(630))

    def call(region, depth):
        # HeatSection header + span offset/count + payload; not a full HID report.
        data = struct.pack("<IHBBII", 646, 0, 1, depth, 0, 630) + payload
        oracle.uc.mem_write(section, data)
        oracle.uc.mem_write(result, bytes(16))
        oracle.uc.reg_write(UC_ARM64_REG_X4, result + 8)
        oracle.call(0x337d0c, oracle.obj, section, region, result)
        status = oracle.uc.reg_read(UC_ARM64_REG_X0)
        pointer, count = struct.unpack("<QI", oracle.uc.mem_read(result, 12))
        return status, pointer, count

    for region in (0, 1):
        status, pointer, count = call(region, 8)
        assert (status, pointer, count) == (0, section + 16, 630)
        assert bytes(oracle.uc.mem_read(pointer, count)) == payload
        print(f"PASS region {region}: 630-byte full-frame payload returned unchanged, no copy")
    status, pointer, count = call(0, 7)
    assert (status, pointer, count) == (0x80000003, 0, 0)
    print("PASS: unsupported depth rejected with 0x80000003")


if __name__ == "__main__":
    main()
