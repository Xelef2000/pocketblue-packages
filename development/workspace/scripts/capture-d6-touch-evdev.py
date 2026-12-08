#!/usr/bin/env python3
"""Bounded read-only raw evdev recording for both D6 touchscreens.

Include initial per-slot state: Linux omits unchanged coordinates even across
contact lifetimes. Never grab devices or send input/feature reports.
"""
import argparse
import array
import fcntl
import glob
import json
import os
import selectors
import signal
import struct
import time


def read_ioctl(fd, number, buffer):
    command = (2 << 30) | (len(buffer) << 16) | (ord('E') << 8) | number
    fcntl.ioctl(fd, command, buffer, True)


def absinfo(fd, code):
    buffer = bytearray(24)
    read_ioctl(fd, 0x40 + code, buffer)
    return struct.unpack('=6i', buffer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--seconds', type=float, default=900)
    args = parser.parse_args()
    if not 0 < args.seconds <= 1800:
        parser.error('seconds must be in (0,1800]')
    devices = []
    for path in glob.glob('/sys/class/input/event*/device/name'):
        with open(path) as stream:
            name = stream.read().strip()
        if 'IPTSD Virtual Microsoft D6' in name and 'touchscreen' in name:
            devices.append(('/dev/input/'+path.split('/')[-3],name))
    if len(devices) != 2:
        raise SystemExit(f'Expected two touchscreens, found {devices}')
    stopping = False
    def stop(_sig, _frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    event = struct.Struct('@llHHi')
    selector = selectors.DefaultSelector()
    fds = []
    try:
        with open(args.output,'x') as output:
            for path,name in devices:
                fd = os.open(path,os.O_RDONLY|os.O_NONBLOCK)
                fds.append(fd)
                slot = absinfo(fd,0x2f)
                count = slot[2]+1
                if not 1 <= count <= 256:
                    raise RuntimeError(f'Unexpected slot range {slot}')
                initial = {}
                for code in (0x35,0x36,0x39):
                    buffer = bytearray(array.array('i',[code]+[0]*count).tobytes())
                    read_ioctl(fd,0x0a,buffer)
                    initial[str(code)] = list(struct.unpack('='+str(count+1)+'i',buffer))[1:]
                output.write(json.dumps(dict(kind='initial',ns=time.time_ns(),
                    device=path,name=name,slot=slot,positions=initial,
                    x=absinfo(fd,0x35),y=absinfo(fd,0x36)))+'\n')
                selector.register(fd,selectors.EVENT_READ,path)
                print(f'Reading {path}: {name}, {count} slots; no grab',flush=True)
            output.flush()
            deadline = time.monotonic()+args.seconds
            while not stopping and time.monotonic()<deadline:
                for key,_ in selector.select(.5):
                    data = os.read(key.fd,event.size*128)
                    if len(data)%event.size:
                        raise RuntimeError('Incomplete input_event')
                    for offset in range(0,len(data),event.size):
                        values = event.unpack_from(data,offset)
                        output.write(json.dumps(dict(kind='event',ns=time.time_ns(),
                            device=key.data,event=values))+'\n')
            output.flush()
    finally:
        for fd in fds:
            os.close(fd)
        selector.close()


if __name__ == '__main__':
    main()
