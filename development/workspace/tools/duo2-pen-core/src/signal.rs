//! Bounded scalar signal stages. All storage is caller-owned or fixed-size.
use crate::Result;

#[derive(Clone, Copy, Debug, Default)]
pub struct Window {
    pub real: [i16; 9],
    pub imag: [i16; 9],
    pub center: i8,
}

pub fn peak(real: &[i16], imag: &[i16], start: u8, end: u8) -> Result<(u8, u32)> {
    if real.len() != imag.len() || (start < end && usize::from(end) > real.len()) {
        return Err("invalid peak bounds".into());
    }
    let (mut index, mut power) = (start, 0);
    for i in start..end {
        let a = i64::from(real[usize::from(i)]);
        let b = i64::from(imag[usize::from(i)]);
        let candidate = (a * a + b * b) as u32;
        if candidate > power {
            index = i;
            power = candidate
        }
    }
    Ok((index, power))
}

pub fn power_window(
    w: &Window,
    roi: [i16; 2],
    coefficients: [f64; 2],
) -> Result<([u32; 9], [u32; 9])> {
    let center = i16::from(w.center);
    let [low, high] = roi;
    if !(0 <= low && low <= center && center <= high && high <= 122)
        || coefficients
            .iter()
            .any(|x| !x.is_finite() || !(0.0..=2.0).contains(x))
    {
        return Err("unsupported physical window".into());
    }
    let start = center - 4;
    let powers: [u32; 9] = std::array::from_fn(|i| {
        let a = i64::from(w.real[i]);
        let b = i64::from(w.imag[i]);
        (a * a + b * b) as u32
    });
    let boundary = if start < low {
        powers[(low - start) as usize]
    } else if center + 4 > high {
        powers[(high - start) as usize]
    } else {
        0
    };
    let scale = boundary as f32;
    let (mut cooked, mut raw) = ([0; 9], [0; 9]);
    for i in 0..9 {
        let antenna = start + i as i16;
        if low <= antenna && antenna <= high {
            cooked[i] = powers[i];
            raw[i] = powers[i];
            continue;
        }
        let (coefficient, shift) = if antenna < low {
            (coefficients[0], low - antenna - 1)
        } else {
            (coefficients[1], antenna - center - 1)
        };
        let value = ((coefficient as f32) / ((1u32 << shift) as f32)) * scale;
        cooked[i] = value as u32;
    }
    Ok((cooked, raw))
}

/// Numeric binary32 acos reconstruction; FP exception flags are out of scope.
pub fn acos_bits(word: u32) -> u32 {
    let absolute = word & 0x7fffffff;
    if absolute > 0x7f800000 {
        return word | 0x00400000;
    }
    let x = f32::from_bits(word);
    let hi = f32::from_bits(0x3fc90fda);
    let lo = f32::from_bits(0x33a22168);
    let pi = f32::from_bits(0x40490fda);
    if absolute >= 0x3f800000 {
        return if absolute == 0x3f800000 {
            if word >> 31 != 0 {
                ((lo + lo) + pi).to_bits()
            } else {
                0
            }
        } else {
            0x7fc00000
        };
    }
    if absolute <= 0x32800000 {
        return (lo + hi).to_bits();
    }
    fn ratio(z: f32) -> f32 {
        let p = z * f32::from_bits(0xbc0dd36b);
        let p = p + f32::from_bits(0xbd2f13ba);
        let p = z * p;
        let p = p + f32::from_bits(0x3e2aaa75);
        let p = z * p;
        let q = z * f32::from_bits(0xbf34e5ae) + 1.0;
        p / q
    }
    if absolute < 0x3f000000 {
        let r = ratio(x * x);
        return (((lo - r * x) - x) + hi).to_bits();
    }
    if word >> 31 != 0 {
        let z = (x + 1.0) * 0.5;
        let s = (f64::from(z).sqrt()) as f32;
        let w = s * ratio(z) - lo;
        return (pi - 2.0 * (s + w)).to_bits();
    }
    let z = (1.0 - x) * 0.5;
    let s = f64::from(z).sqrt() as f32;
    let df = f32::from_bits(s.to_bits() & 0xfffff000);
    let c = (z - df * df) / (s + df);
    (2.0 * ((s * ratio(z) + c) + df)).to_bits()
}

pub fn select_antennas(
    maximum: u8,
    w: &Window,
    output: &mut [f32; 18],
    count: u8,
) -> Result<(bool, u8)> {
    let center = i16::from(w.center);
    let start = (center - 1).max(0);
    let end = (i16::from(maximum) - 1).min(center + 1);
    if start as u8 >= end as u8 {
        return Ok((false, count));
    }
    let count = (end - start + 1) as u8;
    if count > 3 {
        return Err("antenna count exceeds three".into());
    }
    for i in 0..usize::from(count) {
        let slot = i16::from(start as u8) + 4 + i as i16 - center;
        if !(0..9).contains(&slot) {
            return Err("antenna outside window".into());
        }
        let real = f32::from(w.real[slot as usize]);
        let imag = f32::from(w.imag[slot as usize]);
        let norm = real * real + imag * imag;
        if norm == 0.0 {
            return Ok((false, count));
        }
        let inverse = 1.0 / (f64::from(norm).sqrt() as f32);
        output[i * 2] = inverse * real;
        output[i * 2 + 1] = inverse * imag;
    }
    Ok((count > 1, count))
}

pub fn phase_differences(values: &[f32; 18], count: u8) -> Result<[f32; 3]> {
    if count > 3 {
        return Err("phase count exceeds three".into());
    }
    let mut dots = [0.0; 3];
    let mut len = 0;
    for i in 0..usize::from(count) {
        for j in i + 1..usize::from(count) {
            dots[len] = values[i * 2] * values[j * 2] + values[i * 2 + 1] * values[j * 2 + 1];
            len += 1;
        }
    }
    let maximum = if dots[1] <= dots[0] { dots[0] } else { dots[1] };
    let maximum = if dots[2] <= maximum { maximum } else { dots[2] };
    let (mut a, mut b, mut c) = (maximum, maximum, maximum);
    for value in dots.iter().take(len).copied() {
        if value < c {
            c = if b <= value { value } else { b }
        }
        if value < b {
            b = if a <= value { value } else { a }
        }
        if value < a {
            a = value
        }
    }
    Ok([a, b, c].map(|v| f32::from_bits(acos_bits(v.to_bits()))))
}

pub fn snr(
    windows: &[[Window; 16]; 2],
    selectors: [[u8; 2]; 2],
    maximum: [u8; 2],
    mode: u8,
    secondary: bool,
    kind: u32,
) -> Result<[f32; 9]> {
    let mut scores = [0.0; 9];
    if kind == 5 || kind == 6 {
        return Ok(scores);
    }
    let banks = if secondary && (mode == 1 || mode == 2) {
        2
    } else {
        1
    };
    for bank in 0..banks {
        for axis in 0..2 {
            let selector = usize::from(selectors[bank][axis]);
            if selector >= 16 {
                return Err("SNR selector outside captured array".into());
            }
            let mut normalized = [0.0; 18];
            let (valid, count) =
                select_antennas(maximum[axis], &windows[axis][selector], &mut normalized, 0)?;
            if valid {
                let angle = phase_differences(&normalized, count)?[0];
                let limit = f32::from_bits(0x3fc90fdb);
                let angle = if angle.is_nan() {
                    limit
                } else {
                    angle.min(limit)
                };
                scores[bank * 2 + axis] = angle * (-0.636_619_75_f32) + 1.0;
            }
        }
    }
    for (t, l, r) in [(4, 0, 1), (5, 2, 3), (6, 0, 2), (7, 1, 3), (8, 6, 7)] {
        scores[t] = if scores[r] <= scores[l] {
            scores[r]
        } else {
            scores[l]
        }
    }
    Ok(scores)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn peaks_do_not_overflow_or_replace_ties() {
        assert_eq!(
            peak(&[-32768, -32768], &[-32768, -32768], 0, 2).unwrap(),
            (0, 2147483648)
        );
        assert_eq!(peak(&[], &[], 4, 2).unwrap(), (4, 0));
        assert!(peak(&[1], &[1], 0, 2).is_err());
    }
    #[test]
    fn acos_special_words() {
        assert_eq!(acos_bits(0x7fa12345), 0x7fe12345);
        assert_eq!(acos_bits(0x3f800000), 0);
        assert_eq!(acos_bits(0x40000000), 0x7fc00000);
    }
    #[test]
    fn sentinel_is_rejected() {
        assert!(snr(
            &[[Window::default(); 16]; 2],
            [[255, 0], [0, 0]],
            [10, 10],
            0,
            false,
            0
        )
        .is_err());
    }
}
