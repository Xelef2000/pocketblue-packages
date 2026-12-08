#!/usr/bin/env python3
"""Read-only bounded GNOME thread wait-state sampler; no signals or ptrace."""
import json
from pathlib import Path
import sys
import time

pid, seconds = map(int, sys.argv[1:])
if pid <= 1 or not 5 <= seconds <= 300:
    raise SystemExit('usage: record-shell-stacks.py GNOME_PID SECONDS(5..300)')
proc = Path('/proc') / str(pid)
if (proc / 'comm').read_text().strip() != 'gnome-shell':
    raise SystemExit('target is not GNOME Shell')
# Pin the process identity so a PID reused during a restart is not sampled.
identity = (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19]
start = time.clock_gettime(time.CLOCK_BOOTTIME)
while time.clock_gettime(time.CLOCK_BOOTTIME) - start < seconds:
    try:
        if (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19] != identity:
            break
        threads = []
        for task in (proc / 'task').iterdir():
            try:
                threads.append({'tid':int(task.name), 'name':(task / 'comm').read_text().strip(),
                                'wchan':(task / 'wchan').read_text().strip(),
                                'stack':(task / 'stack').read_text().splitlines()})
            except OSError as error:
                threads.append({'tid':int(task.name), 'error':str(error)})
        print(json.dumps({'realtime':time.time(),
                          'boottime':time.clock_gettime(time.CLOCK_BOOTTIME),
                          'pid':pid,'threads':threads}), flush=True)
    except FileNotFoundError:
        break
    time.sleep(0.25)
