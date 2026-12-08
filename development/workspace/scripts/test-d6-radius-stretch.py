#!/usr/bin/env python3
"""Offline feasibility test for size-dependent border compensation.

Uses isolated-contact raw centroids, NOT a full Android/IPTSD replay. Geometry
and border pairs are read from the user's stock library, not fitted to targets.
Radius is either a 4.5mm diagnostic constant or an approximate visible-profile
equivalent width. Android classification, radius history and preprocessing are
not reproduced. Never installs anything or modifies the input library.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import struct
import numpy as np

spec = importlib.util.spec_from_file_location('capture', Path(__file__).with_name('analyze-d6-edge-capture.py'))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def stock_config(path):
    data = Path(path).read_bytes()
    phoff = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    def read(address, fmt):
        for i in range(count):
            typ, _, off, va, _, fs, _, _ = struct.unpack_from('<IIQQQQQQ', data, phoff+i*size)
            if typ == 1 and va <= address and address+struct.calcsize(fmt) <= va+fs:
                return struct.unpack_from(fmt, data, off+address-va)
        raise ValueError('Unmapped address')
    base = 0xc59d94
    if read(base+6, '<H') != (0xc1d,) or read(base+0x3c, '<HH') != (21, 30):
        raise ValueError('Wrong stock library/config layout')
    if read(base+0x870+0x22c+0x4c, '<B') != (1,):
        raise ValueError('Stored stretching not enabled')
    dimensions = np.array(read(base+0x54, '<4I'), float)*.01
    # Android axis0 follows the 30-electrode (long) axis: PrepareTouchInputStructure
    # swaps counts and dimensions before InitCommonTrackingCfg. Captures here
    # use physical horizontal/vertical order, so swap the border-pair axes too.
    pairs = np.array(read(base+0x870+0x22c+0xc, '<8f')).reshape(2, 2, 2)[::-1]
    return dimensions[:2], dimensions[2:], pairs, read(0xe5ee0, '<d')[0], read(0x292378, '<d')[0]


def stretch(position, radius, span, pairs, gain, offset):
    result = position.copy()
    for axis in (0, 1):
        for side in (0, 1):
            distance = position[axis] if side == 0 else span[axis]-position[axis]
            extent = radius+pairs[axis, side, 0]
            shift = radius*gain+offset+pairs[axis, side, 1]
            if distance >= extent:
                continue
            if extent <= shift:
                return None  # Reject singular/negative-gain configuration.
            distance = extent*(distance-shift)/(extent-shift)
            result[axis] = distance if side == 0 else span[axis]-distance
            break
    return np.clip(result, 0, span)/span


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('library'); p.add_argument('raw'); p.add_argument('browser')
    p.add_argument('--omit-duplicate-border', action='store_true',
                   help='Diagnostic ablation; not established stock behavior')
    p.add_argument('--stock-radius', action='store_true',
                   help='Use emulated stock radius leaf functions; requires Unicorn')
    args = p.parse_args()
    oracle = None
    if args.stock_radius:
        spec = importlib.util.spec_from_file_location('oracle', Path(__file__).with_name('d6-stock-radius-oracle.py'))
        oracle_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(oracle_module)
        oracle = oracle_module.RadiusOracle(args.library)
    sensor, span, pairs, gain, offset = stock_config(args.library)
    frames = capture.read_frames(args.raw)
    data = json.loads(Path(args.browser).read_text())
    geometry = data['geometry']
    scale = np.array([geometry['width']/2, geometry['height']])
    pitch = sensor/np.array([20, 29])
    summaries = {mode: [] for mode in ('geometry', 'fixed-radius', 'profile-radius')}
    if oracle:
        summaries['stock-radius'] = []
        summaries['stock-ccl'] = []
        summaries['stock-padding'] = []
    for row in data['rows']:
        if row['end'] != 'pointerup' or row['multitouch']:
            continue
        t = row['target']; panel = t['panel']
        goal = np.array([t['x']*2-panel, t['y']])
        start, end = [geometry['timeOrigin']+row['samples'][i][0] for i in (0, -1)]
        if end-start > 900:
            start, end = start+300, start+900
        samples = {key: [] for key in summaries}
        for timestamp, rid, matrix in frames:
            if rid != (0x3c, 0x0a)[panel] or not start <= timestamp <= end:
                continue
            signal = np.maximum(np.median(matrix)-matrix.astype(float), 0)
            if args.omit_duplicate_border:
                signal[[0, -1], :] = 0
                signal[:, [0, -1]] = 0
            if signal.max() < 16 or signal.sum() == 0:
                continue
            profiles = [signal.sum(axis=1), signal.sum(axis=0)]
            mean = np.array([np.arange(len(v))@v/v.sum() for v in profiles])
            position = mean*pitch+(span-sensor)/2
            samples['geometry'].append(position/span)
            # Diagnostic radius from the stronger central cross-section, not
            # low-SNR rows whose sum/peak can spuriously look very wide.
            ix, iy = np.unravel_index(signal.argmax(), signal.shape)
            profiles = [signal[:, iy], signal[ix, :]]
            radii = np.array([v.sum()/v.max() for v in profiles])*pitch*.5
            radius = max(radii)  # Preserve visible width at a clipped edge.
            for mode, r in [('fixed-radius', 4.5), ('profile-radius', radius)]:
                value = stretch(position, r, span, pairs, gain, offset)
                if value is not None:
                    samples[mode].append(value)
            if oracle:
                # Approximate component bounds with a threshold; stock adaptive
                # CCL and multi-blob splitting are not reproduced here.
                coords = np.argwhere(signal >= 12)
                lo, hi = coords.min(axis=0), coords.max(axis=0)
                radius, border = oracle.radius(matrix, (int(lo[1]), int(lo[0]), int(hi[1]), int(hi[0])))
                value = stretch(position, radius, span, pairs, gain, offset)
                if value is not None:
                    samples['stock-radius'].append(value)
                blobs = oracle.detect(matrix)
                if len(blobs) == 1:
                    x, y, radius = blobs[0]
                    position = np.array([x,y])*pitch+(span-sensor)/2
                    value = stretch(position, radius, span, pairs, gain, offset)
                    if value is not None:
                        samples['stock-ccl'].append(value)
                blobs = oracle.detect(matrix, padding=True)
                if len(blobs) == 1:
                    x, y, radius = blobs[0]
                    position = np.array([x,y])*pitch+(span-sensor)/2
                    value = stretch(position, radius, span, pairs, gain, offset)
                    if value is not None and np.isfinite(value).all():
                        samples['stock-padding'].append(value)
        for mode, values in samples.items():
            if not values:
                continue
            values = np.array(values)
            error = (np.median(values, axis=0)-goal)*scale
            jitter = np.ptp(np.percentile(values, [10,90], axis=0), axis=0)*scale
            summaries[mode].append((np.abs(error), jitter))
            print(row['index']+1, panel, mode, 'error', error.round(2), 'spread', jitter.round(2))
    for mode, rows in summaries.items():
        values = np.array(rows)
        print('SUMMARY', mode, len(rows), 'median/max error XY',
              np.median(values[:,0],axis=0).round(2), np.max(values[:,0],axis=0).round(2),
              'median/max spread XY', np.median(values[:,1],axis=0).round(2), np.max(values[:,1],axis=0).round(2))


if __name__ == '__main__':
    main()
