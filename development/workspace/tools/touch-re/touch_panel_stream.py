"""Stateful application of decoded full-heat packets for paired touch input.

This component models heat/cycle/noise/status state only. It retains decoded
auxiliary records in the caller's packet; blob detection, scan timing, posture
changes and unpaired output routing belong to later pipeline stages.
"""
from dataclasses import replace
from touch_panel_pair import PanelFrame, paired_cycle, stitch_panels


class PanelStream:
    def __init__(self, *, dimension, row_count, left_or_top=0, vertical=True,
                 flip_vertical=False, stride=288, storage_size=None):
        if dimension <= 0 or row_count <= 0 or dimension > stride:
            raise ValueError('Invalid full-heat dimensions')
        if left_or_top not in (0, 1):
            raise ValueError('Invalid region')
        self.geometry = dict(dimension=dimension, row_count=row_count,
            left_or_top=left_or_top, vertical=vertical,
            flip_vertical=flip_vertical, stride=stride)
        if storage_size is None:
            storage_size = stride*row_count*(2 if vertical else 1)
        initial = PanelFrame(0, 0, 0, bytes(storage_size), (0,)*16, 0, 0, (0, 0), 0)
        # Validate stitched capacity before accepting any input.
        stitch_panels((initial, initial), **self.geometry)
        self.panels = (initial, initial)
        self.last_paired_cycle = None
        self.packet_count = 0
        self.pair_count = 0

    def push(self, packet):
        """Apply one packet and return (region, stitched frame) when pair-ready.

        Invalid input leaves the state unchanged. Presence/heat flags reset for
        this region only; payload storage persists between packets. A cycle can
        be emitted again if supplied again: this is not a deduplication layer.
        """
        if packet.region not in (0, 1):
            raise ValueError('Invalid packet region')
        panel = replace(self.panels[packet.region], enabled=0,
            heat_available=0, noise_present=0, status_present=0)
        for update in packet.auxiliary:
            if update.error:
                raise ValueError('Cannot apply an invalid auxiliary record')
            if update.kind == 'header':
                _, cycle, _ = update.values
                panel = replace(panel, enabled=1, cycle=cycle)
            elif update.kind == 'frequency_noise':
                _, values = update.values
                if len(values) > 16:
                    raise ValueError('Too many noise values')
                panel = replace(panel, noise=tuple(values)+panel.noise[len(values):],
                    noise_count=len(values), noise_present=1)
            elif update.kind == 'noise_pen':
                noise, pen = update.values
                panel = replace(panel, status=(pen, noise), status_present=1)
        if packet.heat is not None:
            width, rows, stride = (self.geometry[k] for k in ('dimension', 'row_count', 'stride'))
            if len(packet.heat) != width*rows:
                raise ValueError('Packet heat does not match configured dimensions')
            heat = bytearray(panel.heat)
            for row in range(rows):
                heat[row*stride:row*stride+width] = packet.heat[row*width:(row+1)*width]
            panel = replace(panel, heat=bytes(heat), heat_available=1)
        panels = list(self.panels)
        panels[packet.region] = panel
        cycle = paired_cycle(panels)
        result = None
        if cycle is not None:
            result = stitch_panels(panels, **self.geometry)
            panels[result[0]] = result[1]
        self.panels = tuple(panels)
        self.packet_count += 1
        if result is not None:
            self.last_paired_cycle = cycle
            self.pair_count += 1
        return result
