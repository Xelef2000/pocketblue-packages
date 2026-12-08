"""Portable paired-panel eligibility and heat/metadata stitching.

Callers own packet lifetime, geometry, posture and storage. These primitives do
not choose a profile or consume/clear packets. Native layouts are confined to
oracle tests. Horizontal copying intentionally uses row_count bytes per row,
as the stock routine does; callers must supply the profile's rotated geometry.
"""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class PanelFrame:
    enabled: int
    heat_available: int
    cycle: int
    heat: bytes
    noise: tuple
    noise_count: int
    noise_present: int
    status: tuple
    status_present: int


def paired_cycle(panels):
    """Return the matching cycle, including zero, or None if not ready."""
    if len(panels) != 2:
        raise ValueError('Exactly two panels are required')
    first, second = panels
    if (first.enabled and second.enabled and first.heat_available
            and second.heat_available and first.cycle == second.cycle):
        return first.cycle
    return None


def stitch_panels(panels, *, left_or_top, dimension, row_count,
                  vertical, flip_vertical=False, stride=288):
    """Return (selected region, updated selected frame), without mutating inputs.

    Noise storage retains sixteen entries even when noise_count is smaller:
    the selected panel's count controls merging from both source panels.
    Presence flags merge only at value 1; readiness accepts any nonzero flag.
    """
    if len(panels) != 2 or left_or_top not in (0, 1):
        raise ValueError('Two panels and a valid region are required')
    if min(dimension, row_count) < 0 or stride <= 0:
        raise ValueError('Invalid heat geometry')
    selected = left_or_top ^ int(bool(vertical and flip_vertical))
    destination, source = panels[selected], panels[1-selected]
    length = dimension if vertical else row_count
    offset = row_count * stride if vertical else dimension
    if length > stride or (not vertical and dimension + length > stride):
        raise ValueError('Heat geometry exceeds row stride')
    if row_count:
        end = (row_count-1)*stride + length
        if end > len(source.heat) or offset + end > len(destination.heat):
            raise ValueError('Heat geometry exceeds storage')
    for panel in panels:
        if not 0 <= panel.noise_count <= 16 or len(panel.noise) != 16:
            raise ValueError('Noise storage requires sixteen entries and a bounded count')
        if len(panel.status) != 2:
            raise ValueError('Two status bytes are required')
        if any(not 0 <= value <= 65535 for value in panel.noise):
            raise ValueError('Noise values must be unsigned 16-bit integers')
        if any(not 0 <= value <= 255 for value in panel.status):
            raise ValueError('Status values must be bytes')
    heat = bytearray(destination.heat)
    for row in range(row_count):
        start = row*stride
        heat[offset+start:offset+start+length] = source.heat[start:start+length]
    noise = list(destination.noise)
    status = list(destination.status)
    for panel in panels:
        if panel.noise_present == 1:
            for index in range(destination.noise_count):
                noise[index] = max(noise[index], panel.noise[index])
        if panel.status_present == 1:
            status = [a | b for a, b in zip(status, panel.status)]
    return selected, replace(destination, heat=bytes(heat), noise=tuple(noise), status=tuple(status))
