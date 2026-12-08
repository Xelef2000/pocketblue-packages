"""Independent finite four-state pen Kalman reference.

Uses ordinary binary64 matrix arithmetic. Algebraic equivalence does not imply
bit-identical Eigen evaluation order; differential tests report that separately.
"""

import math
from pen_kalman_noise import measurement_noise, process_noise


def transpose(matrix):
    return list(map(list, zip(*matrix)))


def multiply(a, b):
    columns = transpose(b)
    return [[sum(x * y for x, y in zip(row, col)) for col in columns] for row in a]


def diagonal(n, value):
    return [[value if i == j else 0.0 for j in range(n)] for i in range(n)]


class PositionKalman:
    def __init__(self):
        self.state = None
        self.covariance = diagonal(4, 0.1)
        self.measurement = 0.0
        self.speed = 0.0
        self.previous_xy = (0.0, 0.0)
        self.previous_counter = 0

    def update(self, xy, counter, measurement):
        if len(xy) != 2 or any(not math.isfinite(v) or abs(v) > 2**20 for v in xy):
            raise ValueError("Expected bounded XY pair")
        if not isinstance(counter, int) or not 0 <= counter <= 255:
            raise ValueError("Counter must be uint8")
        if not math.isfinite(measurement) or not 0 <= measurement <= 1e6:
            raise ValueError("Measurement scalar outside bounded range")
        instantaneous_speed = None
        if self.state is None:
            self.state = [float(xy[0]), float(xy[1]), 0.0, 0.0]
        else:
            # Validate the counter before mutating either noise state.
            new_speed, instantaneous_speed, q = process_noise(
                self.speed, self.previous_xy, xy, self.previous_counter, counter
            )
            self.measurement, r = measurement_noise(self.measurement, measurement)
            self.speed = new_speed
            a = [
                [1.0, 0.0, 0.8, 0.0],
                [0.0, 1.0, 0.0, 0.8],
                [0.0, 0.0, 0.8, 0.0],
                [0.0, 0.0, 0.0, 0.8],
            ]
            prediction = [row[0] for row in multiply(a, [[v] for v in self.state])]
            p = multiply(multiply(a, self.covariance), transpose(a))
            for i in range(4):
                p[i][i] += q
            s00, s01, s10, s11 = p[0][0] + r, p[0][1], p[1][0], p[1][1] + r
            det = s00 * s11 - s01 * s10
            if not math.isfinite(det) or det <= 0:
                raise ValueError("Invalid innovation covariance")
            inverse = [[s11 / det, -s01 / det], [-s10 / det, s00 / det]]
            gain = multiply([row[:2] for row in p], inverse)
            residual = [xy[i] - prediction[i] for i in range(2)]
            self.state = [
                v + sum(g * e for g, e in zip(row, residual))
                for v, row in zip(prediction, gain)
            ]
            correction = diagonal(4, 1.0)
            for i in range(4):
                for j in range(2):
                    correction[i][j] -= gain[i][j]
            self.covariance = multiply(correction, p)
        self.previous_xy = tuple(map(float, xy))
        self.previous_counter = counter
        return tuple(self.state[:2]), instantaneous_speed
