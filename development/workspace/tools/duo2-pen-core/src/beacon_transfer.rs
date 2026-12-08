//! Beacon field transfer and bounded initialized vendor/voltage providers.
use crate::snapshot::*;

/// Opaque calibration handles are copied to snapshots, never dereferenced.
pub struct VendorEntry {
    pub token: u64,
    pub vendor: u8,
}
pub fn vendor_entry(cached: Option<&VendorEntry>, table: &[u64; 41], vendor: u8) -> (u64, bool) {
    if let Some(entry) = cached {
        if entry.token != 0 && entry.vendor == vendor {
            return (entry.token, false);
        }
    }
    if vendor > 40 {
        (0, false)
    } else {
        (table[vendor as usize], true)
    }
}
pub fn last_voltage(database: &[u8]) -> Result<Option<u32>, String> {
    if database.len() < 0x1c {
        return Err("truncated voltage history".into());
    }
    if database[0x1a] == 0 {
        return Ok(None);
    }
    let item = database[0x1b] as usize * 29;
    if database.len() < item + 0x26 {
        return Err("voltage history index outside database".into());
    }
    if database[item + 0x25] == 0 {
        return Ok(None);
    }
    if database.len() < item + 0x2a {
        return Err("truncated voltage history item".into());
    }
    Ok(Some(u32at(database, item + 0x26)))
}
pub fn black_input(source: &[u8; 0x445], out: &mut [u8; 0x2d0]) {
    for (target, start) in [
        (0, 0x2a0),
        (8, 0x2a8),
        (16, 0x2b0),
        (24, 0x2b8),
        (32, 0x298),
        (40, 0x2d8),
        (0x2c0, 0x290),
    ] {
        out[target..target + 8].copy_from_slice(&source[start..start + 8]);
    }
    for (target, start) in [(0x30, 0x308), (0x31, 0x309), (0x32, 0x30c)] {
        out[target] = source[start];
    }
    out[0x34..0x2c0].copy_from_slice(&source[4..0x290]);
    out[0x2c8] = 0;
}
pub fn position_input(
    source: &[u8; 0x445],
    out: &mut [u8; 0x408],
    vendor: u64,
    voltage: Option<u32>,
) {
    out[..0x2a0].copy_from_slice(&source[..0x2a0]);
    for (target, start) in [
        (0x2b1, 0x2e0),
        (0x2ac, 0x2d0),
        (0x2a8, 0x2d4),
        (0x2c0, 0x314),
        (0x2c4, 0x318),
        (0x3ec, 0x440),
    ] {
        out[target..target + 4].copy_from_slice(&source[start..start + 4]);
    }
    for (target, start) in [
        (0x2b0, 0x30a),
        (0x2b6, 0x30d),
        (0x2b5, 0x31f),
        (0x2b8, 0x309),
        (0x2b7, 0x308),
        (0x2b9, 0x30e),
        (0x2ba, 0x30f),
        (0x2bb, 0x310),
        (0x2bc, 0x311),
        (0x2c8, 0x31d),
        (0x2c9, 0x31c),
        (0x3f0, 0x31e),
        (0x3f8, 0x444),
    ] {
        out[target] = source[start];
    }
    out[0x3f9] = 0;
    put64(out, 0x400, vendor);
    out[0x2cc..0x3ec].copy_from_slice(&source[0x320..0x440]);
    put32(out, 0x3f4, voltage.unwrap_or(1.0f32.to_bits()));
}
pub fn noise(
    source: &[u8; 0x445],
    out: &mut [u8; 0x128],
    raw: &[u8; 0x600],
    antennas: &[u8],
    thresholds: [u32; 2],
) -> Result<(), String> {
    out[0x8c] = 0;
    if ![1, 2].contains(&source[0x30a])
        || source[0x30d] != 0
        || source[0x309] != 2
        || antennas.is_empty()
    {
        return Ok(());
    }
    if antennas.len() > 255 {
        return Err("beacon noise count exceeds terminating byte loop".into());
    }
    for antenna in antennas {
        if *antenna >= 16 {
            return Err("beacon noise antenna outside recorded DFT window".into());
        }
        let offset = *antenna as usize * 0x30;
        if thresholds[0] < u32at(raw, offset + 0x304) || thresholds[1] < u32at(raw, offset + 4) {
            out[0x8c] = 1;
            break;
        }
    }
    Ok(())
}
