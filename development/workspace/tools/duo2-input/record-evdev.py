#!/usr/bin/env python3
"""Bounded, read-only input counts across device removal/recreation; no grabs."""
import collections
import json
import os
from pathlib import Path
import select
import struct
import sys
import time

seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 180
if not 5 <= seconds <= 300:
    raise SystemExit('duration must be 5..300 seconds')
event = struct.Struct('@llHHi')
fds = {}
counts = collections.Counter()
start = time.clock_gettime(time.CLOCK_BOOTTIME)
next_scan = 0
try:
    while time.clock_gettime(time.CLOCK_BOOTTIME) - start < seconds:
        now = time.clock_gettime(time.CLOCK_BOOTTIME)
        if now >= next_scan:
            for path in Path('/sys/class/input').glob('event*'):
                try:
                    name = (path / 'device/name').read_text().strip()
                    if not (name.startswith('IPTSD Virtual Microsoft ') or name.startswith('Duo2')
                            or name in ('pmic_resin', 'pmic_pwrkey', 'gpio-keys')):
                        continue
                    node = '/dev/input/' + path.name
                    if node not in fds.values():
                        fd = os.open(node, os.O_RDONLY | os.O_NONBLOCK)
                        fds[fd] = node
                        print(json.dumps({'event':'opened','boottime':now,'node':node,'name':name}), flush=True)
                except OSError as error:
                    print(json.dumps({'event':'open_error','boottime':now,'path':str(path),'error':str(error)}), flush=True)
                    continue
            print(json.dumps({'event':'counts','boottime':now,'counts':dict(counts)}), flush=True)
            next_scan = now + 1
        ready, _, _ = select.select(list(fds), [], [], 0.2)
        for fd in ready:
            try:
                data = os.read(fd, event.size * 256)
                if not data:
                    raise OSError('device removed')
                for _, _, kind, code, value in event.iter_unpack(data):
                    node = fds[fd]
                    if kind == 0 and code == 0:
                        counts[node + ':syn_report'] += 1
                    elif kind == 0 and code == 3:
                        counts[node + ':syn_dropped'] += 1
                    elif kind == 1 and code == 330:
                        counts[node + ':touch_' + str(value)] += 1
                    elif kind == 1 and code in (114, 115, 116):
                        print(json.dumps({'event':'hardware_key','realtime':time.time(),
                                          'boottime':time.clock_gettime(time.CLOCK_BOOTTIME),
                                          'node':node,'code':code,'value':value}), flush=True)
            except BlockingIOError:
                pass
            except OSError:
                node = fds.pop(fd)
                os.close(fd)
                print(json.dumps({'event':'removed','boottime':now,'node':node}), flush=True)
finally:
    for fd in fds:
        os.close(fd)
