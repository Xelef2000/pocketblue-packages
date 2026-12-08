"""Hungarian input quantization and square cost matrix, independent of solver."""
import math
from touch_geometry import f32


def quantize_position(position):
    # Add half, truncate toward zero with signed saturation, then retain 16 bits.
    return tuple(max(-0x80000000, min(0x7fffffff, int(f32(x+.5)))) & 0xffff for x in position)


def assignment_costs(tracks, detections, squared_limit):
    size = max(len(tracks), len(detections))
    matrix = []
    for row in range(size):
        for col in range(size):
            if row >= len(tracks) or col >= len(detections):
                matrix.append(1000)
                continue
            dx, dy = (f32(b-a) for a, b in zip(tracks[row], detections[col]))
            distance2 = f32(f32(dx*dx)+f32(dy*dy))
            matrix.append(100 if distance2 > squared_limit else int(f32(math.sqrt(distance2))))
    return size, matrix
