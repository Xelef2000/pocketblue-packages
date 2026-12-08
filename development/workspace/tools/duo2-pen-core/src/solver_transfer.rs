//! Owned snapshot transfer between the position solver and its auxiliary state.
use crate::snapshot::*;
fn copy(dst: &mut [u8], d: usize, src: &[u8], s: usize, n: usize) {
    dst[d..d + n].copy_from_slice(&src[s..s + n]);
}
#[allow(clippy::too_many_arguments)]
pub fn create(
    obj: &[u8; 0xd68],
    coordinates: &[u8; 0x50],
    aux: &mut [u8; 0xe78],
    output: &[u8; 0x128],
    centers: [u8; 2],
    alternate: [u8; 2],
    force: u8,
    raw: &[u8; 0x600],
) {
    copy(aux, 0x600, obj, 0x30, 0x19);
    for (d, s, n) in [
        (0x620, 0xa10, 0x120),
        (0x740, 0x168, 0x48),
        (0x788, 0x120, 0x48),
        (0x7d0, 0x1f8, 0x48),
        (0x818, 0x1b0, 0x48),
        (0x860, 0x6e0, 0x50),
        (0x8b0, 0x730, 0x90),
        (0x940, 0x270, 0x60),
        (0x9a0, 0x2d0, 0x410),
        (0xdb0, 0xb68, 6),
    ] {
        copy(aux, d, obj, s, n);
    }
    aux[..0x600].copy_from_slice(raw);
    aux[0xdb8..0xdf0].fill(0);
    aux[0xe20..0xe30].fill(0);
    copy(aux, 0xdf0, coordinates, 0x10, 16);
    copy(aux, 0xe00, obj, 0x9e0, 16);
    copy(aux, 0xe10, coordinates, 0x40, 16);
    aux[0xe6a] = 0;
    aux[0xe40..0xe42].fill(0);
    copy(aux, 0xe44, obj, 0xe8, 8);
    aux[0xe54..0xe56].copy_from_slice(&centers);
    aux[0xe56..0xe58].copy_from_slice(&alternate);
    put32(aux, 0xe58, 2);
    put32(aux, 0xe5c, 2);
    for (d, s) in [
        (0xe62, 0x26c),
        (0xe64, 0x268),
        (0xe66, 0x26e),
        (0xe68, 0x26a),
        (0xe60, 0xd2c),
    ] {
        copy(aux, d, obj, s, 2);
    }
    if force & 1 != 0 {
        aux[0xe40..0xe42].fill(1);
        put32(aux, 0xe44, 1);
        put32(aux, 0xe48, 1);
    }
    copy(aux, 0xe4c, output, 0x6c, 8);
    put32(aux, 0xe70, 3);
}
pub fn store(
    obj: &mut [u8; 0xd68],
    aux: &[u8; 0xe78],
    output: &mut [u8; 0x128],
    enabled: [u8; 2],
    raw: &mut [u8; 0x600],
) {
    for (axis, enable) in enabled.into_iter().enumerate() {
        if enable == 0 {
            continue;
        }
        for (d, s, n, stride) in [
            (0xa10, 0x620, 0x48, 0x48),
            (0x168, 0x740, 0x24, 0x24),
            (0x120, 0x788, 0x24, 0x24),
            (0x6e0, 0x860, 0x28, 0x28),
            (0x730, 0x8b0, 0x48, 0x48),
            (0x270, 0x940, 0x10, 0x10),
            (0xe8, 0xe44, 4, 4),
            (0xa00, 0xdc0, 8, 8),
            (0xb80, 0xdd0, 8, 8),
            (0x9e0, 0xe00, 8, 8),
            (0x26c, 0xe62, 1, 1),
            (0x268, 0xe64, 1, 1),
            (0x26e, 0xe66, 1, 1),
            (0x26a, 0xe68, 1, 1),
        ] {
            copy(obj, d + axis * stride, aux, s + axis * stride, n);
        }
        if obj[0xd2f] != 0 || aux[0x618] != 0 {
            copy(obj, 0x30 + axis * 8, aux, 0x600 + axis * 8, 8);
        }
        let value = u32at(aux, 0xe58 + axis * 4);
        if value != 2 {
            put32(obj, 0xe8, 5);
            put32(obj, 0xec, 5);
            let offset = if value != 0 { 0x60 } else { 0x64 };
            let count = u32at(obj, offset).wrapping_add(1);
            put32(obj, offset, count);
        }
        let start = if axis == 0 { 0x300 } else { 0 };
        copy(raw, start, aux, start, 0x300);
    }
    if enabled.iter().any(|v| *v != 0) {
        if aux[0xe6a] != 0 {
            copy(output, 0x64, aux, 0xdb8, 8);
            output[0x81] = aux[0xe6a];
        }
        obj[0xb71] = u8::from(aux[0xe6a] != 0);
        if aux[0xe6b] != 0 {
            output[0x87] = 1;
            copy(output, 0x88, obj, 0x168, 0x48);
            copy(output, 0xd0, obj, 0x120, 0x48);
        }
        for (d, s, n) in [(0x2d0, 0x9a0, 0x410), (0xb68, 0xdb0, 6), (0x40, 0x610, 9)] {
            copy(obj, d, aux, s, n);
        }
    }
}
