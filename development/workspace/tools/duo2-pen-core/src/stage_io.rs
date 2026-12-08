//! Fixed-layout stage input/output transfers; address words remain inert tokens.
use crate::snapshot::*;
fn copy(dst: &mut [u8], d: usize, src: &[u8], s: usize, n: usize) {
    dst[d..d + n].copy_from_slice(&src[s..s + n]);
}
pub fn prepare_beacon(
    data: &[u8; 0x169a],
    source: &[u8; 0x1348],
    process: &[u8; 0x180],
    result: &mut [u8; 0x448],
    region: u8,
    obj: u64,
    address: u64,
) -> Result<(), String> {
    let mode = source[0x18] as usize;
    if mode > 7 {
        return Err("invalid beacon mode/region".into());
    }
    if obj > u64::MAX - 0x169a || address > u64::MAX - 0x1348 {
        return Err("address token overflow".into());
    }
    copy(result, 0, process, 0x18, 4);
    copy(result, 4, source, 0x7c, 0x28c);
    for (d, s) in [(0x290, 0x558), (0x298, 7), (0x2b0, 0x12e0), (0x2b8, 0x12e2)] {
        put64(result, d, address + s);
    }
    for (d, s) in [(0x2a0, 0x4c), (0x2a8, 0x38), (0x2d8, 0x18)] {
        put64(result, d, obj + s);
    }
    for (d, s, n) in [
        (0x308, 0x1a, 1),
        (0x309, 0x19, 1),
        (0x30a, 0x18, 1),
        (0x30e, 0x20, 1),
        (0x2d0, 0x10, 4),
        (0x2d4, 0xc, 4),
        (0x30f, 0x2c, 2),
        (0x314, 0xbd8, 8),
        (0x31c, 0x34, 2),
        (0x444, 0x37, 1),
        (0x2e0, 0x12e4, 4),
    ] {
        copy(result, d, source, s, n);
    }
    result[0x30b] = 0;
    result[0x30c] = data[0x48];
    result[0x30d] = if source[0x30c + region as usize] != 0 {
        source[0x434 + region as usize]
    } else {
        0
    };
    result[0x311] = u8::from(source[6] == 1);
    copy(result, 0x2e4 + mode * 4, data, 0x80 + mode * 4, 4);
    result[0x31e] = data[0x1699];
    result[0x31f] = data[0x1698];
    copy(result, 0x440, data, 0x1690, 4);
    copy(result, 0x320, data, 0x1570, 0x120);
    Ok(())
}
pub fn handle_beacon(data: &mut [u8; 0x169a], process: &mut [u8; 0x180], result: &[u8; 0x128]) {
    for (d, s, n) in [
        (0x78, 0x50, 8),
        (0x90, 0x58, 8),
        (0x98, 0x58, 8),
        (0xa0, 0x60, 4),
        (0x88, 0x68, 8),
        (0x80, 0x58, 8),
        (0xee, 0x87, 1),
        (0xc4, 0x78, 12),
        (0xde, 0x64, 1),
        (0xef, 0x88, 6),
        (0x179, 0x120, 1),
        (0xe4, 0x86, 1),
        (0xa8, 0x70, 8),
        (0x20, 0, 80),
    ] {
        copy(process, d, result, s, n);
    }
    if result[0x8e] != 0 {
        copy(data, 0x1570, result, 0x90, 0x90);
    }
    if u32at(process, 0xb4) == 6 {
        process[0xe1] = result[0x85];
    }
}
pub fn copy_beacon(source: &[u8; 0x1348], result: &mut [u8; 16]) {
    for (d, s) in [(8, 0x558), (0, 0x858)] {
        let real = u16at(source, s + 0x10) as i16 as i64;
        let imag = u16at(source, s + 0x22) as i16 as i64;
        put32(result, d, (real * real + imag * imag) as u32);
        put16(result, d + 4, real as u16);
        put16(result, d + 6, imag as u16);
    }
}
pub fn prepare_pressure(
    data: &[u8; 0x169a],
    process: &[u8; 0x180],
    digital: &[u8; 0x34],
    source: &[u8; 0x1348],
    result: &mut [u8; 0x460],
    region: u8,
    address: u64,
) -> Result<(), String> {
    if address > u64::MAX - 0x1348 {
        return Err("address token overflow".into());
    }
    copy(result, 0, source, 0x7c, 0x28c);
    let state = u32at(data, 0x70);
    let active = ![2, 3, 4].contains(&state);
    result[0x314] = u8::from(active && data[0xa4] == 0);
    result[0x317] = u8::from(active);
    result[0x316] = u8::from(data[0xa4] == 1);
    for (d, s, n) in [
        (0x2f0, 0x78, 8),
        (0x2f8, 0x84, 4),
        (0x319, 0xef, 2),
        (0x2d8, 0xc4, 12),
        (0x300, 0x88, 8),
        (0x308, 0xa0, 4),
        (0x311, 0xf4, 1),
        (0x312, 0xe4, 1),
        (0x2d4, 0xd8, 4),
        (0x30c, 0x18, 4),
        (0x2e8, 0xd4, 4),
    ] {
        copy(result, d, process, s, n);
    }
    put64(result, 0x290, address + 0x558);
    put64(result, 0x298, address + 7);
    copy(result, 0x2a0, digital, 0, 0x34);
    result[0x318] = data[0x1698];
    result[0x315] = data[0x48];
    result[0x31b] = if source[0x30c + region as usize] != 0 {
        1
    } else {
        source[0x434 + region as usize]
    };
    for (d, s, n) in [
        (0x310, 0x1a, 1),
        (0x2e4, 0x19, 1),
        (0x2ec, 0x34, 2),
        (0x330, 0x2c, 2),
        (0x333, 0x20, 1),
        (0x458, 0x28, 4),
    ] {
        copy(result, d, source, s, n);
    }
    result[0x31c] = u8::from(source[6] == 1);
    result[0x332] = data[0x1699];
    copy(result, 0x454, data, 0x1690, 4);
    copy(result, 0x334, data, 0x1570, 0x120);
    Ok(())
}
pub fn handle_pressure(
    data: &mut [u8; 0x169a],
    process: &mut [u8; 0x180],
    result: &mut [u8; 0xc8],
) {
    let pressure = u16at(result, 0);
    if pressure > 4096 && pressure < 65535 {
        put16(result, 0, 4096);
    }
    copy(process, 0x74, result, 0, 2);
    process[0xde] = result[2];
    if result[0x31] != 0 {
        for (d, s, n) in [
            (0x78, 0x14, 8),
            (0x80, 0x1c, 8),
            (0xc4, 8, 12),
            (0x90, 0x1c, 8),
            (0x98, 0x1c, 8),
            (0xef, 0x33, 2),
        ] {
            copy(process, d, result, s, n);
        }
        if result[0x36] != 0 {
            copy(data, 0x1570, result, 0x38, 0x90);
        }
    }
    for (d, s, n) in [
        (0xe4, 0x30, 1),
        (0xe6, 0x31, 1),
        (0xec, 0x32, 1),
        (0xd8, 4, 4),
        (0xf4, 0x35, 1),
    ] {
        copy(process, d, result, s, n);
    }
    process[0xf1] = 0;
    if result[0x35] != 0 {
        process[0x78..0x80].fill(255);
        put32(process, 0xc4, 5);
        put32(process, 0xc8, 5);
    }
}
pub fn puc(obj: &mut [u8; 0xd68], source: &mut [u8; 0x408], preserve: bool) {
    if ![1, 2].contains(&source[0x2b0]) {
        return;
    }
    for axis in 0..2 {
        if (source[0x41 + axis] == 0 || source[0x45 + axis] != 0) && source[0x49 + axis] == 0 {
            if obj[0x938 + axis] != 0 {
                source[0x41 + axis] = 1;
                source[0x43 + axis] = 1;
                source[0x45 + axis] = 0;
                source[0x47 + axis] = 0;
                if !preserve && i32at(obj, 0xe8 + axis * 4) == 2 {
                    put32(obj, 0xe8 + axis * 4, 1);
                }
                obj[0x938 + axis] -= 1;
            } else if source[0x4b + axis] != 0 {
                source[0x43 + axis] = 1;
                source[0x47 + axis] = 0;
            }
        } else {
            obj[0x938 + axis] = 20;
        }
    }
}
