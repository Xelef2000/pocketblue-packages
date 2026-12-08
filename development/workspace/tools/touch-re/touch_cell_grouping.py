"""Cell grouping decisions with caller-owned neighbor state and storage callbacks.

Signals and threshold must be finite. Neighbor vectors are mutable scratch
state: preserve their ordering and partial updates between calls.
"""


def group_cell(x, y, bounds, previous_x, previous_y, future_x, future_y,
               diagonals, signal, threshold, label_at, join, link, create,
               current_signal=None):
    xmin, ymin, xmax, ymax = bounds
    current = signal(x, y) if current_signal is None else current_signal
    strong_unlabelled = False
    joined = 0
    if x == xmin:
        count = 0 if y == ymin else 2
        if count:
            previous_x[:2] = [0, 1]
            previous_y[0] = -1
    else:
        previous_x[0], previous_y[0] = -1, 0
        count = 1 if y == ymin else (3 if x == xmax else 4)
        if y != ymin:
            previous_x[1] = -1

    seen = set()
    for i in range(count):
        dx, dy = previous_x[i], previous_y[i]
        if not diagonals and dy == -1 and dx in (-1, 1):
            continue
        u, v = (x+dx) & 65535, (y+dy) & 65535
        label = label_at(u, v)
        if not label:
            strong_unlabelled |= signal(u, v) >= threshold
        elif joined:
            if label != joined and label not in seen:
                seen.add(label)
                status = link(min(joined, label), max(joined, label))
                if status:
                    return status
        elif current >= threshold or signal(u, v) >= threshold:
            join(label)
            joined = label
    if joined:
        return 0
    if strong_unlabelled or current >= threshold:
        return create()

    if x == xmax:
        if y == ymax:
            return 0
        future_x[0], future_y[0] = 0, 1
        count = 1
    else:
        future_x[0], future_y[0] = 1, 0
        if y == ymax:
            count = 2
        else:
            future_x[1] = 1
            count = 3 if y == ymin else 4
    for i in range(count):
        # The native gate refers to the previous-neighbor scratch vectors,
        # not the future vector. Do not replace this with a geometric guess.
        if not diagonals and previous_y[i] == 1 and previous_x[i] in (-1, 1):
            continue
        if signal(x+future_x[i], y+future_y[i]) >= threshold:
            return create()
    return 0
