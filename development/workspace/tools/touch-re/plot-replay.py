#!/usr/bin/env python3
"""Plot emulator output in stock coordinate units (not display pixels)."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('replays', nargs='+', type=Path)
ap.add_argument('--output', required=True)
args = ap.parse_args()
fig, axes = plt.subplots(3, len(args.replays), figsize=(5*len(args.replays), 8), squeeze=False)
for column, path in enumerate(args.replays):
    data = json.loads(path.read_text())
    start = data['frames'][0]['timestamp_ns']
    contacts = [( (f['timestamp_ns']-start)/1e9, c) for f in data['frames']
                for batch in f['batches'] for c in batch if c['state'] == 7]
    for row, field in enumerate(('x', 'y', 'size_x')):
        axes[row, column].scatter([t for t, c in contacts], [c[field] for t, c in contacts], s=2)
        axes[row, column].set_ylabel(field+' (stock units)')
        axes[row, column].grid(alpha=.2)
    axes[0, column].set_title(path.stem.replace('replay-', ''))
    axes[2, column].set_xlabel('Capture time (seconds)')
fig.suptitle('Stock ARM64 replay: active contacts\nStored Zeta settings; neutral alignment; separate panels; no Android ground truth')
fig.tight_layout(rect=(0, 0, 1, .94))
fig.savefig(args.output, dpi=150)
