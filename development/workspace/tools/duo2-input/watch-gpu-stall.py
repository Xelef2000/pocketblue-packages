#!/usr/bin/env python3
"""Bounded read-only GPU-timeout flight recorder; private ftrace instance only."""
import argparse
from collections import deque
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import time


def boottime():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def sample(proc, identity):
    if (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19] != identity:
        raise RuntimeError('GNOME process identity changed')
    threads = []
    for task in (proc / 'task').iterdir():
        try:
            threads.append({'tid': int(task.name), 'name': (task / 'comm').read_text().strip(),
                            'wchan': (task / 'wchan').read_text().strip(),
                            'stack': (task / 'stack').read_text().splitlines()})
        except OSError as error:
            threads.append({'tid': int(task.name), 'error': str(error)})
    return {'realtime': time.time(), 'boottime': boottime(), 'threads': threads}


def run(pid, seconds, out):
    os.umask(0o077)
    out.mkdir()  # Refuse to overwrite earlier evidence.
    proc = Path('/proc') / str(pid)
    if (proc / 'comm').read_text().strip() != 'gnome-shell':
        raise RuntimeError('Target is not GNOME Shell')
    identity = (proc / 'stat').read_text().rsplit(')', 1)[1].split()[19]
    trace = Path('/sys/kernel/tracing/instances') / f'duo2-stall-{os.getpid()}'
    history = deque(maxlen=120)  # At most about 30 seconds of pre-trigger stacks.
    journal = None
    triggered = False
    stream = None
    start = boottime()
    deadline = start + seconds
    status = {'pid': pid, 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'started_realtime': time.time(), 'seconds': seconds, 'triggered': False,
              'result': 'interrupted'}
    trace.mkdir()
    try:
        (trace / 'tracing_on').write_text('0')
        (trace / 'trace_clock').write_text('boot')
        (trace / 'buffer_size_kb').write_text('512')
        events = ['power/suspend_resume', 'drm/drm_vblank_event_delivered'] + [
            'drm_msm_gpu/' + x for x in ('msm_gpu_freq_change', 'msm_gmu_freq_change',
            'msm_gpu_suspend', 'msm_gpu_resume', 'msm_gpu_submit_flush', 'msm_gpu_submit_retired')]
        status['events'] = {}
        for event in events:
            control = trace / 'events' / event / 'enable'
            status['events'][event] = control.exists()
            if control.exists():
                control.write_text('1')
        (trace / 'tracing_on').write_text('1')
        with (out / 'journal-reader.log').open('w') as errors:
            journal = subprocess.Popen(['journalctl', '-k', '-b', '-f', '-n', '0',
                '-o', 'json', '--no-pager', '-g', 'timed out waiting for response'],
                stdout=subprocess.PIPE, stderr=errors)
            os.set_blocking(journal.stdout.fileno(), False)
            pending = b''
            while boottime() < deadline:
                if journal.poll() is not None:
                    raise RuntimeError(f'Journal reader exited: {journal.returncode}')
                row = sample(proc, identity)
                if triggered:
                    stream.write(json.dumps(row) + '\n')
                else:
                    history.append(row)
                ready, _, _ = select.select([journal.stdout], [], [], 0.25)
                if ready:
                    pending += os.read(journal.stdout.fileno(), 65536)
                    while b'\n' in pending:
                        line, pending = pending.split(b'\n', 1)
                        event = json.loads(line)
                        message = event.get('MESSAGE', '')
                        if 'HFI_H2F_MSG_GX_BW_PERF_VOTE' not in message:
                            continue
                        with (out / 'triggers.jsonl').open('a') as triggers:
                            triggers.write(json.dumps(event) + '\n')
                        if not triggered:
                            triggered = status['triggered'] = True
                            status['trigger_realtime'] = time.time()
                            (out / 'trigger-kernel-trace.txt').write_text((trace / 'trace').read_text())
                            stream = (out / 'shell-stacks.jsonl').open('w')
                            for old in history:
                                stream.write(json.dumps(old) + '\n')
                            history.clear()
                            deadline = min(deadline, boottime() + 10)
            status['result'] = 'captured' if triggered else 'no timeout observed'
    except Exception as error:
        status['result'] = 'error'
        status['error'] = str(error)
        raise
    finally:
        if stream:
            stream.close()
        else:
            # A user-reported freeze may have no GPU error. Preserve the
            # rolling history on manual stop or expiry as well.
            with (out / 'shell-stacks.jsonl').open('w') as saved:
                for row in history:
                    saved.write(json.dumps(row) + '\n')
        if journal:
            journal.terminate()
            try:
                journal.wait(timeout=3)
            except subprocess.TimeoutExpired:
                journal.kill()
                journal.wait()
            journal.stdout.close()
        (trace / 'tracing_on').write_text('0')
        # Retain the final bounded trace even when no trigger occurred.
        (out / 'kernel-trace.txt').write_text((trace / 'trace').read_text())
        (out / 'buffer-stats.json').write_text(json.dumps({
            str(p.relative_to(trace)): p.read_text() for p in (trace / 'per_cpu').glob('cpu*/stats')}, indent=2))
        (trace / 'events/enable').write_text('0')
        trace.rmdir()
        status['finished_realtime'] = time.time()
        (out / 'status.json').write_text(json.dumps(status, indent=2) + '\n')


if __name__ == '__main__':
    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int)
    parser.add_argument('seconds', type=int)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if args.pid <= 1 or not 5 <= args.seconds <= 3600 or not args.out.is_absolute():
        parser.error('require PID >1, seconds 5..3600, and an absolute new output directory')
    run(args.pid, args.seconds, args.out)
