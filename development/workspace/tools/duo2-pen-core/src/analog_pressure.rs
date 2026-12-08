//! Analog pressure selection and position orchestration.
use crate::{beacon_flow::Position, pressure, snapshot::*};
pub struct Config {
    pub antennas: [u8; 2],
    pub table: [pressure::BinCalibration; 10],
    pub vendor: u64,
    pub voltage: Option<u32>,
}
fn position_input(source: &[u8; 0x460], out: &mut [u8; 0x408], cfg: &Config) {
    out[..0x400].fill(0);
    out[..4].copy_from_slice(&source[0x30c..0x310]);
    out[4..0x290].copy_from_slice(&source[..0x28c]);
    out[0x290..0x2a0].copy_from_slice(&source[0x290..0x2a0]);
    out[0x2b0] = 5;
    for (target, start) in [
        (0x2b6, 0x31b),
        (0x2b7, 0x310),
        (0x2b8, 0x2e4),
        (0x2b9, 0x333),
        (0x2ba, 0x330),
        (0x2bb, 0x331),
        (0x2bc, 0x31c),
        (0x2c8, 0x2ed),
        (0x2c9, 0x2ec),
        (0x3f0, 0x332),
    ] {
        out[target] = source[start];
    }
    put64(out, 0x400, cfg.vendor);
    out[0x3ec..0x3f0].copy_from_slice(&source[0x454..0x458]);
    out[0x2cc..0x3ec].copy_from_slice(&source[0x334..0x454]);
    put32(out, 0x3f4, cfg.voltage.unwrap_or(1.0f32.to_bits()));
}
fn level(
    data: &mut [u8; 0x48],
    out: &mut [u8; 0xc8],
    source: &[u8; 0x460],
    scratch: &mut [u8; 0x560],
    cfg: &Config,
    position: &mut impl Position,
) -> Result<(), String> {
    position_input(source, scratch[..0x408].as_mut().try_into().unwrap(), cfg);
    let valid = [scratch[0x530], scratch[0x531]];
    if source[0x316] == 0 {
        if valid[0] == 0 {
            put16(out, 0, u16at(scratch, 0x53c));
            return Ok(());
        }
        if valid[1] == 0 {
            put16(out, 0, u16at(scratch, 0x538));
            return Ok(());
        }
        let px = scratch[0x53a];
        let py = scratch[0x53e];
        if (i32::from(px) - i32::from(py)).abs() > 1 {
            return Ok(());
        }
        let value = u16at(scratch, 0x538);
        put16(out, 0, value);
        if value == 0 || px != py {
            return Ok(());
        }
        scratch[0x2b1] = px;
        scratch[0x2b2] = px;
    } else {
        if valid[0] == 0 || valid[1] == 0 {
            return Ok(());
        }
        put16(scratch, 0x2b1, 0x606);
    }
    let (first, last) = scratch.split_at_mut(0x410);
    position.run(
        first[..0x408].as_mut().try_into().unwrap(),
        last[..0x128].as_mut().try_into().unwrap(),
    )?;
    data[0x38] = 1;
    Ok(())
}
pub fn run(
    data: &mut [u8; 0x48],
    out: &mut [u8; 0xc8],
    source: &[u8; 0x460],
    scratch: &mut [u8; 0x560],
    cfg: &Config,
    position: &mut impl Position,
) -> Result<(), String> {
    scratch[0x410..0x52c].fill(0);
    put16(scratch, 0x530, 0);
    put64(scratch, 0x538, 0);
    scratch[0x460..0x468].copy_from_slice(&source[0x2f0..0x2f8]);
    for (target, start) in [(0x80, 0x312), (0x82, 0x31a), (0x83, 0x319)] {
        scratch[0x410 + target] = source[start];
    }
    put16(out, 0, 0);
    data[0x38] = 0;
    let active = source[0x314] != 0;
    if !active && source[0x316] == 0 {
        return Ok(());
    }
    if active {
        let masks = [u32at(source, 0x34), u32at(source, 0x38)];
        data[0x39] = u8::from(masks[0] & 1 != 0 && masks[1] & 1 != 0);
        for (axis, mask) in masks.into_iter().enumerate() {
            if mask & 0x7f == 0 {
                continue;
            }
            out[2] = 0;
            put16(out, 0, 0);
            put32(data, 8, 0);
            put32(data, 0xc + axis * 4, 0);
            let [first, last] = cfg.antennas;
            if last >= 16 {
                return Err("analog pressure antenna outside DFT window".into());
            }
            let raw = position.raw();
            let base = if axis == 0 { 0x300 } else { 0 };
            let powers: [u32; 16] = std::array::from_fn(|i| u32at(raw, base + i * 0x30 + 4));
            let mut maximum = 0;
            for antenna in first..=last {
                let power = powers[antenna as usize];
                if (mask >> antenna) & 1 != 0 && maximum < power {
                    maximum = power;
                    data[0x18] = antenna;
                    put32(data, 8, power);
                    put32(data, 0xc + axis * 4, power);
                }
            }
            let (power, index) = pressure::second_bin(data[0x18], first, last, mask, &powers)?;
            put32(data, 0x14, power);
            data[0x19] = index;
            if u32at(data, 8) == 0 || power == 0 {
                put16(scratch, 0x538 + axis * 4, u16at(data, 0x34 + axis * 2));
            } else {
                let value = pressure::index(data[0x18], data[0x19], &powers, &cfg.table)?;
                put16(scratch, 0x538 + axis * 4, value);
                scratch[0x53a + axis * 4] = data[0x18];
                put16(data, 0x34 + axis * 2, value);
            }
            scratch[0x530 + axis] = 1;
        }
    }
    level(data, out, source, scratch, cfg, position)?;
    if active {
        out[0x31..0x33].copy_from_slice(&data[0x38..0x3a]);
    }
    if data[0x38] != 0 {
        let posout = &scratch[0x410..];
        for (target, start, size) in [
            (0x30, 0x80, 1),
            (0x1c, 0x58, 8),
            (0x14, 0x50, 8),
            (0x33, 0x83, 1),
            (0x34, 0x82, 1),
            (8, 0x74, 8),
            (0x10, 0x7c, 4),
            (0x24, 0x64, 8),
            (0x36, 0x87, 1),
        ] {
            out[target..target + size].copy_from_slice(&posout[start..start + size]);
        }
        if posout[0x87] != 0 {
            out[0x38..0xc8].copy_from_slice(&posout[0x88..0x118]);
        }
    } else {
        for (target, start, size) in [
            (0x14, 0x2f0, 8),
            (0x30, 0x312, 1),
            (0x1c, 0x2f8, 8),
            (0x33, 0x319, 1),
            (0x34, 0x31a, 1),
            (8, 0x2d8, 12),
            (0x24, 0x300, 8),
        ] {
            out[target..target + size].copy_from_slice(&source[start..start + size]);
        }
    }
    out[0x35] = source[0x311];
    Ok(())
}
