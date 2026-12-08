"""Retained per-axis PUC status and source flags."""

import struct


def update_puc(obj, source, preserve_status):
    if source[0x2B0] not in (1, 2):
        return
    for axis in range(2):
        if (not source[0x41 + axis] or source[0x45 + axis]) and not source[0x49 + axis]:
            if obj[0x938 + axis]:
                source[0x41 + axis] = source[0x43 + axis] = 1
                source[0x45 + axis] = source[0x47 + axis] = 0
                offset = 0xE8 + axis * 4
                if (
                    not preserve_status
                    and struct.unpack_from("<i", obj, offset)[0] == 2
                ):
                    struct.pack_into("<i", obj, offset, 1)
                obj[0x938 + axis] -= 1
            elif source[0x4B + axis]:
                source[0x43 + axis] = 1
                source[0x47 + axis] = 0
        else:
            obj[0x938 + axis] = 20
