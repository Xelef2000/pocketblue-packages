"""Independent finite-domain forward edge candidate decision.

Returns the decision and output coordinate, including writes on rejected paths.
This does not apply the candidate or implement backward prediction/history.
"""
from touch_geometry import f32


def forward_candidate(state, bounds, margin, movement_threshold, source, output):
    x, y = state['position']
    px, py = state['predicted']
    width, height = bounds
    dx, dy = f32(px-x), f32(py-y)
    ax, ay = (-dx if dx < 0 else dx), (-dy if dy < 0 else dy)
    if source == 1:
        margin = f32(margin*3.)
        movement_threshold = f32(movement_threshold*.25)
    near = ((f32(margin+py) >= height and y != height) or
            (py <= margin and y != 0.) or (px <= margin and x != 0.) or
            (f32(margin+px) >= width and x != width))
    if not near:
        return False, output, ['interior']
    xmin, ymin, xmax, ymax = state['rectangle']
    if f32(xmax-xmin) < 8. and f32(ymax-ymin) < 8.:
        return False, output, ['small-history']
    floor = -2. if state['status'] == 3 else 0.
    mx, my = (f32(a-b) for a, b in zip(state['current'], state['previous']))
    branches = []
    left_valid = False
    if px < floor or (movement_threshold <= -mx and px <= margin):
        candidate_y = y if ax == 0. else f32(y+f32(f32(dy/ax)*x))
        output = (0., candidate_y)
        left_valid = 0. <= candidate_y <= height
        branches.append('left')
    if px > f32(width-floor) or (mx >= movement_threshold and px >= f32(width-margin)):
        candidate_y = y if ax == 0. else f32(y+f32(f32(dy/ax)*f32(width-x)))
        output = (width, candidate_y)
        branches.append('right')
        if left_valid or 0. <= candidate_y <= height:
            return True, output, branches
    elif left_valid:
        return True, output, branches
    if py < floor or (movement_threshold <= -my and py <= margin):
        candidate_x = x if ay == 0. else f32(x+f32(f32(dx/ay)*y))
        output = (candidate_x, 0.)
        branches.append('top')
    else:
        if py <= f32(height-floor) and (my < movement_threshold or py < f32(height-margin)):
            return False, output, branches+['rejected']
        candidate_x = x if ay == 0. else f32(x+f32(f32(dx/ay)*f32(height-y)))
        output = (candidate_x, height)
        branches.append('bottom')
    return True, output, branches
