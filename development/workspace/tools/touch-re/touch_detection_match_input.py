"""Coordinate quantization for detector assignment inputs."""
from touch_geometry import f32
from touch_detection_palm_map import unsigned_coordinate


def assignment_position(position,scale,motion=None):
    if motion is not None:
        position=[f32(value+delta) for value,delta in zip(position,motion)]
    return tuple(unsigned_coordinate(f32(f32(value*gain)+.5))&65535 for value,gain in zip(position,scale))
