//! Retained high-frequency hover threshold, with explicit caller-owned snapshots.
use crate::snapshot::*;
pub fn update(
    data: &mut [u8; 0xd68],
    source: &[u8; 0x408],
    profile: &[u8; 8],
    config: &[u8; 0x4c0],
    database: &mut [u8],
    peaks: [u8; 2],
) -> Result<(), String> {
    if ![1, 2].contains(&source[0x2b0]) {
        return Ok(());
    }
    if (0..2).any(|axis| data[0xd4 + axis * 2..0xd6 + axis * 2].contains(&peaks[axis])) {
        put32(data, 0xe0, 0);
        return Ok(());
    }
    let time = u32at(source, 0x2a8);
    let identity = u32at(source, 0x2ac);
    let vendor = source[0x2b7];
    if database.len() < (0x14c + usize::from(vendor) * 8).max(0x28) || database.len() > 0x94c {
        return Err("invalid hover database size".into());
    }
    if time.wrapping_sub(u32at(data, 0xb5c)) > 600_000_000
        || data[0xb60] != vendor
        || identity != 0 && u32at(data, 0xb64) != identity
    {
        put32(data, 0xf4, u32at(profile, 4));
        let mut initial = u32at(profile, 0) as f32;
        if vendor != 0 && source[0x3f8] < 2 {
            initial *= f32at(database, 0x148 + usize::from(vendor) * 8);
        }
        put32(data, 0x100, initial.to_bits());
    }
    let values = [0x178, 0x174, 0x17c, 0x19c, 0x198, 0x1a0]
        .map(|off| (f64::from(u32at(data, off) as f32).sqrt()) as f32);
    let magnitude = values[1..].iter().fold(values[0], |a, b| a + b);
    let total = magnitude as u32;
    let mut count = u32at(data, 0xfc);
    if count < 10 && source[0x2b8] == 2 {
        count += 1;
        if count == 10 {
            let v = u32at(data, 0xf8);
            put32(data, 0xf4, v);
        }
    } else {
        count = u32::MAX;
    }
    put32(data, 0xfc, count);
    let magnitude = total as f32;
    if source[0x2b9] == 0
        && source[0x2b8] == 2
        && (source[0x41] == 0 || source[0x45] != 0)
        && (source[0x42] == 0 || source[0x46] != 0)
    {
        let alpha = f32at(config, 0x4bc);
        let value = alpha * magnitude + f32at(data, 0x100) * (1.0 - alpha);
        put32(data, 0x100, value.to_bits());
        if count > 9 && total < u32at(data, 0xf4) {
            put32(data, 0xf8, total);
            put32(data, 0xfc, 0);
        }
    }
    put32(data, 0xb5c, time);
    data[0xb60] = vendor;
    if identity != 0 {
        put32(data, 0xb64, identity);
    }
    let threshold = u32at(data, 0xf4);
    if u32at(data, 0xe0) == 1 {
        if magnitude < f32at(config, 0x4b4) * threshold as f32 {
            put32(data, 0xe0, 0);
        }
    } else if f32at(config, 0x4b8) * (threshold as f32) < magnitude {
        put32(data, 0xe0, 1);
    }
    put32(database, 0x24, threshold);
    Ok(())
}
