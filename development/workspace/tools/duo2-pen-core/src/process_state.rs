//! Bounded processing setup. Address fields are inert replay tokens, never dereferenced.
use crate::snapshot::*;
pub fn hover_height(left: u32, right: u32, mode: u8, mut high: u32, mut low: u32) -> u8 {
    let power = left.max(right);
    if ![1, 2].contains(&mode) {
        high >>= 2;
        low >>= 2;
    }
    if power > high {
        0
    } else if power > low {
        1
    } else {
        2
    }
}
pub fn magnitudes(
    source: &[u8; 0x12e9],
    output: &[u8; 0x1c],
    result: &mut [u8; 0x68],
    address: u64,
    modes: &[u8],
) -> Result<(), String> {
    let mode = source[0x18];
    let mapped = *modes
        .get(mode as usize)
        .ok_or("pen mode outside magnitude lookup table")?;
    if address > u64::MAX - 0x12f0 {
        return Err("source token overflow".into());
    }
    for (target, offset) in [
        (0, 0x558),
        (8, 7),
        (0x18, 0xb58),
        (0x28, 0x308),
        (0x30, 0x430),
        (0x38, 0x3c),
        (0x50, 0x7c),
    ] {
        put64(result, target, address + offset);
    }
    put32(result, 0x44, source[0xb8] as u32);
    result[0x58] = source[0x12e8];
    result[0x41] = mode;
    result[0x40] = mapped;
    result[0x48] = source[0x1a];
    result[0x10..0x14].copy_from_slice(&output[0x18..0x1c]);
    result[0x5c..0x60].copy_from_slice(&source[0x28..0x2c]);
    result[0x61] = source[0x20];
    Ok(())
}
#[allow(clippy::too_many_arguments)]
pub fn initialize(
    data: &mut [u8; 0x1568],
    source: &mut [u8; 0x12f0],
    output: &mut [u8; 0x180],
    cfg: &[u8; 0x70],
    enabled: [u8; 2],
    tables: &[Vec<u8>; 2],
    counts: [usize; 2],
    regions: &[Vec<u8>; 2],
    address: u64,
) -> Result<(), String> {
    if address > u64::MAX - 0x12f0 {
        return Err("source token overflow".into());
    }
    let mode = source[0x18];
    output[0xb0] = mode;
    output[0x130..0x134].copy_from_slice(&source[0x24..0x28]);
    output[0xe2] = u8::from(source[0x12e9] == 1);
    data[0x48] = output[0xe2];
    output[0xf3] = 0;
    output[0xe3] = u8::from(source[0xb9] != 0 || source[0xba] != 0);
    output[0x17a] = source[0x35];
    let count = u32at(data, 0x1550);
    let gap = u16at(data, 0x1560) as u32;
    for axis in 0..2 {
        let target = 8 + axis * 8;
        if count == 1 || enabled[axis] != 0 {
            put32(output, target, 0);
            output[target + 4..target + 8].copy_from_slice(&cfg[0x20 + axis * 4..0x24 + axis * 4]);
            let antenna = source[0x12e1 - axis];
            if count > 1
                && antenna != 255
                && crate::centroid::region_index(1 - axis, antenna, counts, regions)? != 0
            {
                let size = u16at(cfg, 0x6c + axis * 2) as usize;
                for offset in if axis == 0 {
                    [0x30e, 0xc5]
                } else {
                    [0x436, 0x1e5]
                } {
                    if offset + size * 2 > source.len() {
                        return Err("region stitch outside process input".into());
                    }
                    source.copy_within(offset + size..offset + size * 2, offset);
                }
            }
        } else {
            let width = u32at(cfg, 0x28 + axis * 4);
            let first = source[7 + axis * 2] as usize;
            let last = source[8 + axis * 2] as usize;
            if first.max(last) >= tables[axis].len() {
                return Err("geometry selector outside topology".into());
            }
            put32(
                output,
                target,
                width
                    .wrapping_add(gap)
                    .wrapping_mul(tables[axis][first] as u32),
            );
            put32(
                output,
                target + 4,
                width.wrapping_add(
                    width
                        .wrapping_add(gap)
                        .wrapping_mul(tables[axis][last] as u32),
                ),
            );
        }
    }
    if [0, 6].contains(&mode) {
        data[0x48] = 0;
    }
    put64(data, 0x38, address + 0xe58);
    put64(data, 0x40, address + 0xbe8);
    output[0xee] = 0;
    put32(output, 0xb8, 0);
    put64(output, 0xc4, 0x600000006);
    output[0x12c..0x130].copy_from_slice(&source[0x28..0x2c]);
    Ok(())
}
pub fn reset_position(
    data: &mut [u8; 0xd68],
    output: &mut [u8],
    border: [u8; 8],
) -> Result<(), String> {
    if output.len() < 0xa8 {
        return Err("short position output".into());
    }
    data[0x93c] = 50;
    data[0xd8..0xe8].fill(0);
    data[0x938..0x93b].fill(0);
    put32(data, 0xfc, u32::MAX);
    put32(output, 0x70, 8.0f32.to_bits());
    put64(output, 0xa0, u32::MAX as u64);
    for off in [0x270, 0x278, 0x280, 0x288, 0x290, 0x298, 0x2c0, 0x2c8] {
        put64(data, off, (-1.0f64).to_bits());
    }
    data[0xb68..0xb6b].fill(0);
    data[0xb6d] = 0;
    data[0xb71] = 0;
    for off in [0xb30, 0xb38, 0xb40, 0xb48, 0xb50] {
        put64(data, off, 65535.0f64.to_bits());
    }
    put64(data, 0x30, 3.0f64.to_bits());
    put64(data, 0x38, 3.0f64.to_bits());
    data[0x40..0x49].fill(0);
    data[0xd38..0xd40].copy_from_slice(&border);
    data[0xd40] = 0;
    data[0xd48..0xd68].fill(0);
    Ok(())
}
pub fn reset(
    data: &mut [u8; 0x169a],
    output: &mut [u8; 0x180],
    border: [u8; 8],
) -> Result<(), String> {
    reset_position((&mut data[0xa8..0xe10]).try_into().unwrap(), output, border)?;
    put32(data, 0x143c, 0);
    // LegacyDigital::reset clears only these bytes; retained payload stays intact.
    for (start, end) in [(0xe18, 0xe20), (0xe40, 0xe45), (0xe48, 0xe4c)] {
        data[start..end].fill(0);
    }
    put32(data, 0x1470, 10);
    put32(data, 0x1474, 10);
    let saved: u32 = u32at(data, 0x54);
    data[0x4c..0x5c].fill(0);
    data[0x8c..0xa8].fill(0);
    for off in (0x5c..0xa4).step_by(8) {
        put32(data, off, 3);
        put32(data, off + 4, 3);
    }
    data[0x58] = 7;
    put32(data, 0x54, saved);
    Ok(())
}
