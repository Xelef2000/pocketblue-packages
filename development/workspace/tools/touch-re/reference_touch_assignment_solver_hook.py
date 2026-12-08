"""Whole Hungarian solver replacement; source grouping/application remain native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_assignment_solver import solve_assignment


def calculate(r, obj, inputs):
    rows, cols, stride = r.read(obj, '<3B')
    n = max(rows, cols)
    if n > 48 or stride < n:
        raise ValueError('Unsupported Hungarian dimensions/stride')
    r.write(obj, '<2B', n, n)
    if n == 0:
        return 0, 0
    marks, costs = r.read(obj+8, '<2Q')
    result = solve_assignment([list(r.read(costs+i*stride*2, '<'+str(n)+'H')) for i in range(n)])
    pointers = r.read(inputs+0x20, '<8Q')
    names = ('match', 'forest', 'slack_row', 'column', 'parent', 'row_dual', 'col_dual', 'slack')
    for k, (ptr, name) in enumerate(zip(pointers, names)):
        r.write(ptr, '<'+str(n)+('B' if k < 5 else 'H'), *result[name])
    for i in range(n):
        r.write(costs+i*stride*2, '<'+str(n)+'H', *result['cost'][i])
        r.write(marks+i*stride+result['match'][i], '<B', 1)
    return n, result['augmentations']


def install_reference_touch_assignment_solver(r):
    stats = dict(calls=0, sizes={}, augmentations=0)
    def replace(uc, address, size, unused):
        n, augmentations = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1))
        stats['calls'] += 1
        stats['sizes'][n] = stats['sizes'].get(n, 0)+1
        stats['augmentations'] += augmentations
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5bea24, end=0x5bea24)
    return stats
