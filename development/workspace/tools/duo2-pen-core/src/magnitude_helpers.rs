//! Magnitude bit selection and noise-state transitions over bounded inputs.
use crate::snapshot::*;
pub fn slice_offset(mode: u8) -> u8 {
    match mode {
        2 => 4,
        0 => 8,
        _ => 0,
    }
}
pub fn attributes(bit: u8, mode: u32) -> Result<[bool; 2], String> {
    if (mode == 0 && bit > 1) || (mode == 5 && bit > 5) {
        return Err("bit attributes would read outside initialized native local".into());
    }
    let first = match mode {
        0..=2 => bit < 2,
        4 => bit & 0xfb == 0,
        5 => bit == 0,
        _ => false,
    };
    let second = match mode {
        1 | 2 => bit == 0,
        4 => bit < 4,
        _ => false,
    };
    Ok([first, second])
}
pub struct Accumulator {
    pub real: u32,
    pub imag: u32,
    pub maximum: u32,
    pub antenna: u8,
}
pub fn accumulate(
    state: &mut Accumulator,
    raw: &[u8; 48],
    powers: &[u32; 9],
    which: u8,
    index: u8,
) -> Result<(), String> {
    if which >= 2 || index >= 9 {
        return Err("invalid bit-data window".into());
    }
    let i = index as usize;
    state.real = state
        .real
        .wrapping_add(i16::from_le_bytes(raw[8 + i * 2..10 + i * 2].try_into().unwrap()) as u32);
    state.imag = state
        .imag
        .wrapping_add(i16::from_le_bytes(raw[26 + i * 2..28 + i * 2].try_into().unwrap()) as u32);
    if state.maximum < powers[i] {
        state.maximum = powers[i];
        state.antenna = raw[44].wrapping_add(index);
    }
    Ok(())
}
pub fn clear_noise(data: &mut [u8; 0x5b7], noise: [[u16; 2]; 2], sigma: [[u16; 2]; 2]) {
    let mut clean = [false; 2];
    for axis in 0..2 {
        clean[axis] = (0..2).all(|j| {
            u32::from(noise[axis][j])
                < ((f64::from(sigma[axis][j]).sqrt() * f64::from(data[0x5b6])) as u32)
        });
    }
    if !clean.iter().any(|v| *v) {
        data[0x5ad] = 0;
        return;
    }
    put32(
        data,
        0x5a4,
        if clean[0] && clean[1] {
            2
        } else if clean[0] {
            0
        } else {
            1
        },
    );
    data[0x5ad] = 1;
}
pub fn clear_local(
    data: &mut [u8; 0x5b7],
    free: [bool; 2],
    powers: [[u32; 2]; 2],
    sigma: [[u16; 2]; 2],
) {
    let gain = u64::from(data[0x5ae]) * 2;
    let mut clear = [false; 2];
    for axis in 0..2 {
        let [a, b] = powers[axis];
        let other = if axis == 1 { powers[0][1] } else { b };
        clear[axis] = free[axis]
            && ((gain * u64::from(sigma[axis][0]) < u64::from(a) && other < a >> 2)
                || (gain * u64::from(sigma[axis][1]) < u64::from(b) && a < b >> 2));
    }
    if clear.iter().any(|v| *v) {
        put32(
            data,
            0x5a4,
            if clear[0] && clear[1] {
                2
            } else if clear[0] {
                0
            } else {
                1
            },
        );
    }
}
