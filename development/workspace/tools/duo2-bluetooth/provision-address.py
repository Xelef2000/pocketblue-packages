#!/usr/bin/env python3
"""Set a missing Duo 2 Bluetooth public address from a privately mounted record.

Default is read-only. --apply changes only the unconfigured controller's
runtime management state; it does not write the persist filesystem.
"""
import argparse
import os
from pathlib import Path
import re
import socket
import stat
import struct
import sys
import time

HEADER = b'\x01\x01\x06'
NONE = 0xffff
CONFIGURED = 0x0003
UNCONFIGURED = 0x0036
CONFIG_INFO = 0x0037
SET_PUBLIC = 0x0039
PUBLIC = 0x2


def parse_record(record):
    if len(record) != 9 or record[:3] != HEADER:
        raise ValueError('invalid factory record')
    # The record stores Bluetooth wire order, least significant byte first.
    address = record[3:][::-1]
    if address in (b'\0' * 6, b'\xff' * 6) or address[0] & 1:
        raise ValueError('invalid public address')
    return address


def read_record(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('factory record is not a regular file')
        return parse_record(os.read(fd, 10))
    finally:
        os.close(fd)


def request(sock, opcode, index, payload=b''):
    sock.sendall(struct.pack('<HHH', opcode, index, len(payload)) + payload)
    deadline = time.monotonic() + 5
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Bluetooth management response timed out')
        sock.settimeout(remaining)
        frame = sock.recv(4096)
        if len(frame) < 6:
            raise ValueError('short management event')
        event, event_index, length = struct.unpack_from('<HHH', frame)
        body = frame[6:]
        if len(body) != length:
            raise ValueError('malformed management event')
        if event_index != index or event not in (1, 2):
            continue
        if len(body) < 3:
            raise ValueError('short management response')
        # Both Command Complete and Command Status start with opcode, status.
        reply_op, status = struct.unpack_from('<HB', body)
        if reply_op != opcode:
            continue
        if status:
            raise RuntimeError(f'Bluetooth management command failed (status {status})')
        if event == 2:
            continue
        return body[3:]


def unconfigured_indexes(payload):
    if len(payload) < 2:
        raise ValueError('short controller list')
    count, = struct.unpack_from('<H', payload)
    if len(payload) != 2 + count * 2:
        raise ValueError('invalid controller list')
    return list(struct.unpack_from(f'<{count}H', payload, 2))


def expected_controller():
    if b'microsoft,surface-duo2' not in Path('/sys/firmware/devicetree/base/compatible').read_bytes().split(b'\0'):
        raise ValueError('not a Surface Duo 2')
    matches = []
    for entry in Path('/sys/class/bluetooth').glob('hci*'):
        match = re.fullmatch(r'hci(\d+)', entry.name)
        if match and (entry / 'device/driver').resolve() == Path('/sys/bus/serial/drivers/hci_uart_qca').resolve():
            matches.append(int(match.group(1)))
    if len(matches) != 1 or matches[0] >= NONE:
        raise ValueError('expected exactly one Qualcomm UART controller')
    return matches[0]


def provision(sock, index, address, apply):
    indexes = unconfigured_indexes(request(sock, UNCONFIGURED, NONE))
    if index not in indexes:
        configured = unconfigured_indexes(request(sock, CONFIGURED, NONE))
        if index in configured:
            return 'Qualcomm controller is already configured; no address changed'
        raise RuntimeError('Qualcomm controller is not ready')
    info = request(sock, CONFIG_INFO, index)
    if len(info) != 10:
        raise ValueError('unexpected controller configuration response')
    manufacturer, supported, missing = struct.unpack('<HII', info)
    if manufacturer != 29 or not supported & PUBLIC or missing != PUBLIC:
        raise ValueError('controller configuration requires manual review')
    if not apply:
        return 'Unconfigured Qualcomm controller needs factory public address; no changes made'
    # bdaddr_t uses wire order, the reverse of conventional display order.
    request(sock, SET_PUBLIC, index, address[::-1])
    return 'Factory public address submitted to the controller; verify BlueZ separately'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise ValueError('must run as root')
    index = expected_controller()
    address = read_record(args.record)
    with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW | socket.SOCK_CLOEXEC,
                       socket.BTPROTO_HCI) as sock:
        sock.settimeout(5)
        sock.bind((NONE, 3))  # HCI_CHANNEL_CONTROL
        print(provision(sock, index, address, args.apply))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        print('duo2-bluetooth:', exc, file=sys.stderr)
        sys.exit(1)
