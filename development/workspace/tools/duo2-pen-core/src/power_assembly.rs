//! Complete power-window assembly and common-position validity bookkeeping.
use crate::{
    signal::{self, Window},
    snapshot::*,
};
pub fn assemble(
    state: &mut [u8; 0x169a],
    output: &mut [u8; 0x180],
    source: &[u8; 0x1348],
    raw: &[u8; 0x600],
    hover: u8,
    ring: bool,
    coefficients: [[f32; 2]; 2],
) -> Result<bool, String> {
    if hover > 2 {
        return Err("Unverified hover mode".into());
    }
    let count = if ring { 2 } else { 1 };
    let mut windows = [[Window::default(); 2]; 2];
    for (t, pair) in windows.iter_mut().enumerate().take(count) {
        for (axis, w) in pair.iter_mut().enumerate() {
            let selector = source[0x12e4 + t * 2 + axis];
            if selector >= 16 {
                return Err("Unverified DFT selector".into());
            }
            let off = selector as usize * 0x30 + if axis == 0 { 0x300 } else { 0 };
            let center = raw[off + 46];
            if (
                i16::from(raw[off + 44] as i8),
                i16::from(raw[off + 45] as i8),
            ) != (i16::from(center) - 4, i16::from(center) + 4)
            {
                return Err("Nonstandard nine-bin DFT window".into());
            }
            w.center = center as i8;
            for i in 0..9 {
                w.real[i] =
                    i16::from_le_bytes(raw[off + 8 + i * 2..off + 10 + i * 2].try_into().unwrap());
                w.imag[i] =
                    i16::from_le_bytes(raw[off + 26 + i * 2..off + 28 + i * 2].try_into().unwrap());
            }
        }
    }
    let counts = [u16at(state, 0x1694), u16at(state, 0x1696)];
    if counts.contains(&0) {
        return Err("Invalid physical antenna counts".into());
    }
    let mut results = [[([0_u32; 9], [0_u32; 9]); 2]; 2];
    for (t, pair) in windows.iter().enumerate().take(count) {
        for (axis, w) in pair.iter().enumerate() {
            let roi = [
                i16::from(source[7 + axis * 2]),
                i16::from(source[8 + axis * 2]),
            ];
            let center = i16::from(w.center);
            if !(0 <= roi[0] && roi[0] <= center && center <= roi[1] && roi[1] <= 122) {
                return Err(format!(
                    "Unsupported physical window: transmitter={t} axis={axis} center={center} roi={roi:?} antenna_counts={counts:?} mode={}",
                    source[0x18]
                ));
            }
            if coefficients[axis]
                .iter()
                .any(|v| !v.is_finite() || !(0.0..=2.0).contains(v))
            {
                return Err("Unverified extrapolation coefficients".into());
            }
            results[t][axis] = signal::power_window(w, roi, coefficients[axis].map(f64::from))?;
        }
    }
    let mut consistent = true;
    let mut boundary = false;
    for (axis, antenna_count) in counts.iter().enumerate() {
        let powers = results[0][axis].0;
        let mut peak = 0;
        for i in 1..9 {
            if powers[i] > powers[peak] {
                peak = i;
            }
        }
        let center = windows[0][axis].center as i16;
        consistent &= (center - 4 + peak as i16) as u8 == center as u8;
        boundary |= center == 0 || center as u16 == antenna_count - 1;
    }
    for (t, pair) in windows.iter().enumerate().take(count) {
        for (axis, w) in pair.iter().enumerate() {
            let off = t * 0x48 + axis * 0x24;
            for i in 0..9 {
                put32(state, 0x1570 + off + i * 4, results[t][axis].0[i]);
                put32(state, 0x1600 + off + i * 4, results[t][axis].1[i]);
            }
            state[0x1690 + t * 2 + axis] = w.center as u8;
        }
    }
    output[0x178] = u8::from(boundary);
    Ok(consistent)
}
pub fn common(
    state: &mut [u8; 0x169a],
    output: &mut [u8; 0x180],
    source: &[u8; 0x1348],
    hover: u8,
    coefficients: [[f32; 2]; 2],
) -> Result<(), String> {
    let mode = source[0x18];
    if mode > 7 {
        return Err("unbounded pen processing mode".into());
    }
    let prior = if mode == 5 {
        u32at(state, 0x94)
    } else {
        u32at(source, 0x1320 + mode as usize * 4)
    };
    let valid = !(2..=4).contains(&prior);
    state[0x1698] = u8::from(valid);
    state[0x1699] = 1;
    let raw = source[0x558..0xb58].try_into().unwrap();
    if !assemble(
        state,
        output,
        source,
        raw,
        hover,
        valid && matches!(mode, 1 | 2),
        coefficients,
    )? {
        state[0x1699] = 0;
    }
    Ok(())
}
