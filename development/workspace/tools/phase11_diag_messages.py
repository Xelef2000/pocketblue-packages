#!/usr/bin/env python3
"""Enable and capture Qualcomm DIAG F3 messages from the Phase 11 TCP broker."""

import os
import re
import struct
import sys

from qcsuper.inputs.tcp_connector import TcpConnector
from qcsuper.protocol.messages import DIAG_EXT_MSG_CONFIG_F


class MessageCapture:
    def __init__(self, diag, output_path):
        self.diag = diag
        self.output = open(output_path, "ab", buffering=0)

    def on_init(self):
        # Avoid diag-router's broken SET_ALL_MSG_MASK path: it broadcasts a
        # NULL SSID range and then dereferences it in diag_cntl_send_msg_mask.
        # Program each range explicitly instead. The list is the table from
        # linux-msm/diag router/masks.h.
        ranges = (
            # Surface Duo 2's AK0991x driver uses SSID 0x7d (125), beyond
            # linux-msm/diag's obsolete first-range endpoint of 120.
            # Keep the legacy first table request within its compiled range,
            # then extend only across the sensor-driver SSIDs we need.  A
            # 0..199 request hits an off-by-one in diag-router and is rejected.
            (0, 120), (122, 125), (500, 506), (1000, 1007), (2000, 2008),
            (3000, 3014), (4000, 4010), (4500, 4573), (4600, 4615),
            (5000, 5033), (5500, 5516), (6000, 6081), (6500, 6521),
            (7000, 7003), (7100, 7111), (7200, 7201), (8000, 8000),
            (8500, 8529), (9000, 9008), (9500, 9510), (10200, 10210),
            (10251, 10255), (10300, 10300), (10350, 10377),
            (10400, 10416), (0xC000, 0xC063),
        )
        # Keep the high-volume SLPI boot from overflowing the DIAG path. The
        # hardware probe is in the AK0991x/TXC driver group (125). Registry
        # and framework SSIDs are intentionally suppressed here because their
        # boot flood can make the DIAG transport drop the probe result.
        ssid_masks = {}
        for item in os.environ.get("PHASE11_SSID_MASKS", "125:0x1f").split(","):
            ssid, mask = item.split(":", 1)
            ssid_masks[int(ssid, 0)] = int(mask, 0)
        for first, last in ranges:
            masks = [
                ssid_masks.get(ssid, 0)
                for ssid in range(first, last + 1)
            ]
            request = struct.pack("<BHHH", 4, first, last, 0)
            request += struct.pack(f"<{len(masks)}I", *masks)
            opcode, payload = self.diag.send_recv(
                DIAG_EXT_MSG_CONFIG_F, request, accept_error=True
            )
            print(
                f"mask {first:#06x}-{last:#06x}: "
                f"opcode={opcode:#x} payload={payload[:12].hex()}",
                flush=True,
            )

        # Read the explicitly extended sensor-driver range back. Operation 3
        # returns a status/reserved prefix followed by one u32 mask per SSID.
        opcode, payload = self.diag.send_recv(
            DIAG_EXT_MSG_CONFIG_F,
            struct.pack("<BHH", 3, 122, 125),
            accept_error=True,
        )
        # diag-router's GET implementation normalizes an extended query back
        # to the compiled 0..120 range and does not return that normalized
        # range in the packet. A 487-byte response is exactly that legacy
        # table, so it cannot be used to claim an SSID-125 readback.
        if len(payload) == 3 + 121 * 4:
            result = "legacy 0..120 response (SSID 125 not readable)"
        else:
            mask_offset = 3 + (125 - 122) * 4
            mask_125 = struct.unpack_from("<I", payload, mask_offset)[0]
            result = f"mask={mask_125:#x}"
        print(
            f"readback SSID 125: opcode={opcode:#x} {result} "
            f"payload_size={len(payload)}",
            flush=True,
        )

    def on_message(self, opcode, payload):
        frame = bytes([opcode]) + payload
        self.output.write(struct.pack("<I", len(frame)) + frame)
        strings = re.findall(rb"[ -~]{4,}", payload)
        # DIAG_EXT_MSG_F has an 11-byte timestamp prefix followed by the
        # compiled message descriptor: line (u16), SSID (u16), mask (u32).
        descriptor = ""
        if opcode == 0x79 and len(payload) >= 19:
            line, ssid, mask = struct.unpack_from("<HHI", payload, 11)
            num_args = payload[1]
            args = struct.unpack_from(f"<{num_args}I", payload, 19)
            arg_text = ",".join(f"{arg:#x}" for arg in args)
            descriptor = (
                f" line={line} ssid={ssid} mask={mask:#x}"
                f" args=[{arg_text}]"
            )
        print(
            f"message opcode={opcode:#x} size={len(payload)}{descriptor} "
            + " | ".join(item.decode("ascii", "replace") for item in strings),
            flush=True,
        )

    def __del__(self):
        self.output.close()


def main():
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} HOST:PORT OUTPUT")

    diag = TcpConnector(sys.argv[1])
    diag.add_module(MessageCapture(diag, sys.argv[2]))
    diag.run()


if __name__ == "__main__":
    main()
