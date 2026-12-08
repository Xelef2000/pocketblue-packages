#!/usr/bin/env python3
"""One bounded GNOME backtrace; briefly pauses target, then detaches. No calls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def capture(out, root):
    executable = root / 'usr/libexec/gdb'
    data = root / 'usr/share/gdb'
    if not executable.is_file() or not (data / 'python/gdb/__init__.py').is_file():
        raise RuntimeError('Complete extracted GDB and Python support required')
    result = subprocess.run(['pgrep', '-u', '1000', '-x', 'gnome-shell'],
                            capture_output=True, text=True, check=True, timeout=3)
    pids = result.stdout.split()
    if len(pids) != 1:
        raise RuntimeError('Expected exactly one user GNOME Shell')
    pid = int(pids[0])
    proc = Path('/proc') / str(pid)
    identity = (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19]
    env = dict(os.environ, LD_LIBRARY_PATH=str(root / 'usr/lib64'))
    metadata = {'pid': pid, 'start_ticks': identity, 'started_realtime': time.time(),
                'intervention': 'Debugger briefly stops threads; may affect recovery timing.'}
    command = ['timeout', '-s', 'INT', '-k', '5', '12', str(executable),
               '--data-directory=' + str(data), '-nx', '-nh', '-batch',
               '-iex', 'set auto-load off', '-iex', 'set debuginfod enabled off',
               '-ex', 'set pagination off', '-ex', f'attach {pid}',
               '-ex', 'thread apply all bt 30', '-ex', 'detach']
    with (out / 'userspace-backtrace.log').open('x') as stream:
        if (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19] != identity:
            raise RuntimeError('Target identity changed')
        result = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT)
    metadata['returncode'] = result.returncode
    metadata['finished_realtime'] = time.time()
    if proc.exists():
        metadata['target_state_after'] = next(l for l in (proc / 'status').read_text().splitlines() if l.startswith('State:'))
        metadata['tracer_after'] = next(l for l in (proc / 'status').read_text().splitlines() if l.startswith('TracerPid:'))
    (out / 'userspace-backtrace.json').write_text(json.dumps(metadata, indent=2) + '\n')
    return result.returncode


if __name__ == '__main__':
    os.umask(0o077)
    out = Path(sys.argv[1])
    root = Path(os.environ['DUO2_STALL_GDB_ROOT'])
    if not out.is_absolute() or not out.is_dir() or not root.is_absolute():
        raise SystemExit('Require existing absolute output directory and GDB root')
    raise SystemExit(capture(out, root))
