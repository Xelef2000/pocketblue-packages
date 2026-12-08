"""Bounded detector tap-history decision for finite, nonempty initialized tracks."""
import struct
from touch_geometry import f32


def evaluate(track, cfg, *, mode, posture, frame_flag, strength, inside):
    def read(data, off, fmt):
        return struct.unpack_from('<'+fmt, data, off)[0]
    age = read(track, 0x2c, 'H')
    if age == 0:
        raise ValueError('Nonempty history required')
    count = min(age, 10)
    def result(reason):
        return reason == 'accepted', count, reason
    maximum = max(cfg[12], (posture['base']+(5 if posture['value'] == 1 else 0))&255)
    if age < cfg[11 if frame_flag else 10] or age > maximum:
        return result('age')
    if read(track, 0x34, 'H') > 2:
        return result('streak')
    index = track[0x259]
    kind = read(track, 0x78+index*0x30, 'I')
    if kind != 4 and (mode or kind != 1):
        if kind not in (0, 2) or read(track, 0x78+((index+9)%10)*0x30, 'I') != 4:
            return result('kind')
    area = read(track, 0x254, 'H')
    if area > read(cfg, 8, 'H'):
        return result('large')
    if area < read(cfg, 6 if posture['value'] == 1 else 4, 'H') or track[0x44] == 1:
        if not inside or strength < f32(.15):
            return result('virtual')
    if read(track, 0x54, 'f') > 4.:
        return result('peak')
    if strength < (0.0949999988079071, 0.10999999940395355)[mode]:
        return result('strength')
    extra_x = read(cfg, 16, 'b') if track[0x43] == 1 else 0
    extra_y = read(cfg, 17, 'b') if track[0x43] == 1 else 0
    if f32(read(track, 0x50, 'f')/float(age)) > f32(2.4):
        extra_x += 3
        extra_y += 3
    low_x = low_y = f32(3.4028234663852886e38)
    high_x = high_y = 0.
    sx = sy = sz = 0.
    for i in range(count):
        off = 0x60+((index+10-i)%10)*0x30
        x, y, vx, vy, vz = struct.unpack_from('<5f', track, off)
        low_x, high_x = min(low_x, x), max(high_x, x)
        low_y, high_y = min(low_y, y), max(high_y, y)
        kind = read(track, off+24, 'I')
        if i and kind != 4 and (mode or kind != 1):
            return result('history-kind')
        sx, sy, sz = f32(sx+vx), f32(sy+vy), f32(sz+vz)
    if f32(high_y-low_y) > cfg[18] or f32(high_x-low_x) > cfg[18]:
        return result('motion')
    reciprocal = f32(1./count)
    x, y, z = f32(reciprocal*sx), f32(reciprocal*sy), f32(reciprocal*sz)
    tx, tz = float(extra_x+read(cfg, 2, 'h')), float(extra_y+read(cfg, 0, 'h'))
    if x < tx and z < tz:
        return result('low-signal')
    if y > read(cfg, 13, 'b'):
        return result('background')
    dx, dz = f32(x-y), f32(z-y)
    if x >= tx and z < tz:
        passed = dx >= read(cfg, 15, 'b')
    elif z >= tz and x < tx:
        passed = dz >= read(cfg, 14, 'b')
    else:
        passed = dx >= read(cfg, 15, 'b') or dz >= read(cfg, 14, 'b')
    return result('accepted' if passed else 'contrast')
