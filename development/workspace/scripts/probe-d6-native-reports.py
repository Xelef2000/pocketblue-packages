#!/usr/bin/env python3
"""Bounded D6 default-report experiment with automatic driver restoration.

Requires --run to change state. Stops/masks only the three D6 IPTSD workers,
temporarily selects generic HID for controller re-enumeration, records reports,
then re-enumerates with the original HID policy and restarts those workers.
No vendor feature writes, firmware flashing, or persisted boot configuration.
"""
import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import time

SPI = Path('/sys/bus/spi/devices/spi0.0')
DRIVER = Path('/sys/bus/spi/drivers/spi_hid')
POLICY = Path('/sys/module/hid/parameters/ignore_special_drivers')
UNITS = ['iptsd-duo2@'+p+'.service' for p in ('left', 'right', 'pen')]
IDENTITY = 'HID_ID=001C:0000045E:00000C1D'


def command(*args):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=20).stdout.strip()


def device():
    matches = [p for p in Path('/sys/class/hidraw').glob('hidraw*/device')
               if IDENTITY in (p/'uevent').read_text()]
    if len(matches) != 1:
        raise RuntimeError('Expected exactly one Microsoft D6 hidraw')
    if SPI.resolve() not in matches[0].resolve().parents:
        raise RuntimeError('D6 is not on expected spi0.0')
    return matches[0]


def wait_device():
    for _ in range(100):
        try:
            return device()
        except (OSError, RuntimeError):
            time.sleep(.1)
    raise RuntimeError('D6 did not re-enumerate')


def rebind():
    if (SPI/'driver').exists():
        if (SPI/'driver').resolve() != DRIVER:
            raise RuntimeError('Unexpected SPI driver')
        (DRIVER/'unbind').write_text('spi0.0')
    (DRIVER/'bind').write_text('spi0.0')


def restore(state):
    try:
        POLICY.write_text(state['policy'])
        rebind()
        restored = wait_device()
        bound = (restored/'driver').resolve().name
        if bound != 'hid-multitouch':
            raise RuntimeError('Restore bound unexpected driver: '+bound)
    finally:
        command('systemctl', 'unmask', '--runtime', *UNITS)
        command('systemctl', 'start', *UNITS)
    command('systemctl', 'is-active', *UNITS)
    print('RESTORED hid-multitouch and all three IPTSD workers', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--seconds', type=int, default=90)
    action = p.add_mutually_exclusive_group()
    action.add_argument('--run', action='store_true')
    action.add_argument('--recover', action='store_true')
    args = p.parse_args()
    if os.geteuid() != 0:
        p.error('root required, including preflight')
    if not 10 <= args.seconds <= 120:
        p.error('seconds must be10..120')
    state_path = args.output.with_suffix('.recovery.json')
    if args.recover:
        if not state_path.exists():
            print('No recovery state; experiment did not start', flush=True)
            return
        state = json.loads(state_path.read_text())
        if state.get('restored'):
            print('Already restored', flush=True)
            return
        restore(state)
        state['restored'] = True
        state_path.write_text(json.dumps(state))
        return
    dev = device()
    if (dev/'driver').resolve().name != 'hid-multitouch' or POLICY.read_text().strip() != '0':
        raise RuntimeError('Unexpected initial HID binding/policy')
    for unit in UNITS:
        if command('systemctl', 'is-enabled', unit) != 'enabled':
            raise RuntimeError('Refusing to alter non-enabled unit '+unit)
        command('systemctl', 'is-active', unit)
    if args.output.exists() or state_path.exists():
        raise RuntimeError('Output/recovery path already exists; use a fresh name')
    print('Preflight passed:', dev.resolve(), 'original policy0, workers active/enabled', flush=True)
    if not args.run:
        print('No changes: add --run for bounded experiment', flush=True)
        return
    state = {'policy': POLICY.read_text().strip()}
    with state_path.open('x') as stream:
        json.dump(state, stream)
    def interrupted(signum, frame):
        raise InterruptedError('Signal '+str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    grabbed = []
    fd = None
    try:
        command('systemctl', 'mask', '--runtime', *UNITS)
        command('systemctl', 'stop', *UNITS)
        POLICY.write_text('1')
        rebind()
        dev = wait_device()
        bound = (dev/'driver').resolve().name
        POLICY.write_text(state['policy'])
        if bound != 'hid-generic':
            raise RuntimeError('Expected hid-generic, got '+bound)
        # Prevent experimental native pointer events clicking the desktop.
        for event in dev.glob('input/input*/event*'):
            handle = os.open('/dev/input/'+event.name, os.O_RDONLY | os.O_NONBLOCK)
            grabbed.append(handle)
            fcntl.ioctl(handle, 0x40044590, 1)  # EVIOCGRAB, D6 inputs only.
        path = '/dev/'+dev.parent.name
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        print('CAPTURING default reports via', path, 'driver', bound,
              'grabbed input nodes', len(grabbed), 'seconds', args.seconds, flush=True)
        counts = Counter()
        end = time.monotonic()+args.seconds
        total = 0
        with args.output.open('xb') as stream:
            while time.monotonic() < end and total < 32*1024*1024:
                if not select.select([fd], [], [], min(1, max(0, end-time.monotonic())))[0]:
                    continue
                report = os.read(fd, 8192)
                if not report:
                    raise RuntimeError('D6 input disconnected')
                counts[(report[0], len(report))] += 1
                record = struct.pack('<QH', time.time_ns(), len(report))+report
                stream.write(record)
                total += len(record)
        print('REPORT COUNTS', {f'{rid:02x}/{length}': n for (rid, length), n in counts.items()}, flush=True)
    finally:
        if fd is not None:
            os.close(fd)
        for handle in grabbed:
            os.close(handle)
        # Ignore a second termination while carrying out recovery.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        restore(state)
        state['restored'] = True
        state_path.write_text(json.dumps(state))


if __name__ == '__main__':
    main()
