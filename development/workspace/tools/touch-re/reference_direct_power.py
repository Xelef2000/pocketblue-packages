"""Callable bridge for reconstructed power assembly."""

from pen_power_assembly import assemble_windows


def run_power(runtime, obj, out, inp, dfts, hover, ring):
    if hover not in (0, 1, 2):
        raise ValueError("Unverified hover mode")
    count = 2 if ring & 1 else 1
    config = runtime.read(runtime.read(0xC2E3A8, "<Q")[0], "<Q")[0]
    coefficients = tuple(
        runtime.read(config + 0x140 + hover * 16 + axis * 8, "<2f") for axis in range(2)
    )
    roi = tuple(runtime.read(inp + 7 + axis * 2, "<2B") for axis in range(2))
    windows = []
    for transmitter in range(count):
        pair = []
        for axis in range(2):
            selector = runtime.read(inp + 0x12E4 + transmitter * 2 + axis, "<B")[0]
            if selector >= 16:
                raise ValueError("Unverified DFT selector")
            dft = dfts + (0x300 if axis == 0 else 0) + selector * 0x30
            start, end, center = runtime.read(dft + 0x2C, "<bbB")
            if (start, end) != (center - 4, center + 4):
                raise ValueError("Nonstandard nine-bin DFT window")
            pair.append(
                (runtime.read(dft + 8, "<9h"), runtime.read(dft + 0x1A, "<9h"), center)
            )
        windows.append(tuple(pair))
    powers, consistent, boundary = assemble_windows(
        windows, roi, coefficients, runtime.read(obj + 0x1694, "<2H")
    )
    for transmitter, pair in enumerate(powers):
        for axis, (cooked, raw) in enumerate(pair):
            offset = transmitter * 0x48 + axis * 0x24
            runtime.write(obj + 0x1570 + offset, "<9I", *cooked)
            runtime.write(obj + 0x1600 + offset, "<9I", *raw)
            runtime.write(
                obj + 0x1690 + transmitter * 2 + axis,
                "<B",
                windows[transmitter][axis][2],
            )
    runtime.write(out + 0x178, "<B", boundary)
    return int(consistent)
