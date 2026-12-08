//! Free-axis magnitude search and bit decisions. The tenth power entry is
//! intentional: the recovered inclusive radius loop can inspect index nine.
use crate::snapshot::*;
pub struct Window {
    pub index: u8,
    pub raw: [u8; 48],
    pub powers: [u32; 10],
    pub blocked: [bool; 10],
}
impl Window {
    fn present(&self) -> bool {
        self.index != 255
    }
    fn real(&self, i: usize) -> i64 {
        i16::from_le_bytes(self.raw[8 + i * 2..10 + i * 2].try_into().unwrap()) as i64
    }
    fn imag(&self, i: usize) -> i64 {
        i16::from_le_bytes(self.raw[26 + i * 2..28 + i * 2].try_into().unwrap()) as i64
    }
}
fn valid(windows: &[Window; 2]) -> Result<(), String> {
    if windows.iter().any(|w| w.present() && w.index >= 16) {
        Err("magnitude DFT outside recorded window".into())
    } else {
        Ok(())
    }
}
pub struct SearchInput {
    pub windows: [[Window; 2]; 2],
    pub sigma: [[u16; 2]; 2],
    pub bounds: [[u8; 2]; 2],
}
pub fn search(
    data: &[u8; 0x5b7],
    work: &mut [u8; 12],
    state: &mut u32,
    mut axis: u8,
    input: &SearchInput,
) -> Result<bool, String> {
    if axis >= 2 {
        return Ok(false);
    }
    let mut retried = false;
    let mut any_allowed = false;
    loop {
        let a = axis as usize;
        let windows = &input.windows[a];
        let sigmas = input.sigma[a];
        valid(windows)?;
        if !windows.iter().all(Window::present) {
            return Ok(false);
        }
        let [low, high] = input.bounds[a];
        let mut candidates = [[0_u32, 0, 0, 1]; 2];
        for (j, w) in windows.iter().enumerate() {
            let start = w.raw[44] as i8 as i32;
            for center in 0..9 {
                let absolute = center as i32 + start;
                if !(low..=high).contains(&(absolute as u8)) {
                    continue;
                }
                let (first, last) = if center == 0 || absolute == i32::from(low) {
                    (center, center + 1)
                } else {
                    (
                        center - 1,
                        center + usize::from(center != 8 && absolute != i32::from(high)),
                    )
                };
                let (mut real, mut imag, mut maximum, mut peak, mut count) =
                    (0_i64, 0_i64, 0_u32, 0_u32, 0_u32);
                for i in first..=last {
                    if !w.blocked[i] || data[0x5ad] != 0 {
                        real += w.real(i);
                        imag += w.imag(i);
                        count += 1;
                        any_allowed = true;
                        if maximum < w.powers[i] {
                            maximum = w.powers[i];
                            peak = (start + i as i32) as u8 as u32;
                        }
                    }
                }
                let power = (real * real + imag * imag) as u32;
                let best = &mut candidates[j];
                if count != 0 && best[0] / (best[3] * best[3]) < power / (count * count) {
                    *best = [power, maximum, peak, count];
                }
            }
        }
        if !any_allowed {
            return Ok(false);
        }
        let chosen = usize::from(candidates[0][0] <= candidates[1][0]);
        let other = 1 - chosen;
        let [power, maximum, peak, count] = candidates[chosen];
        let sigma = u64::from(sigmas[chosen]);
        if u64::from(data[0x5ae]) * sigma * 2 < u64::from(maximum)
            && sigma * u64::from(data[0x5af]) * u64::from(count) * 2 < u64::from(power)
        {
            let offset = peak as i32 - windows[chosen].raw[44] as i8 as i32;
            if !(0..9).contains(&offset) {
                return Err("selected magnitude antenna outside window".into());
            }
            let independent = u64::from(windows[other].powers[offset as usize])
                < u64::from(sigmas[other]) * u64::from(data[0x5b2]);
            let previous = u32at(data, 0x5a4);
            if independent || previous != 2 || axis == 0 {
                *state = if independent || previous == 2 { 0 } else { 2 };
                work[0] = peak as u8;
                work[1] = offset as u8;
                put32(work, 4, u32::from(axis));
                work[8] = windows[chosen].index;
                work[9] = chosen as u8;
                work[10] = other as u8;
                if independent {
                    return Ok(true);
                }
                if previous != 2 {
                    return Ok(false);
                }
                axis = 1;
                retried = true;
                continue;
            }
            *state = 1;
            return Ok(true);
        }
        if retried {
            *state = 1;
            return Ok(true);
        }
        return Ok(false);
    }
}
pub struct DecisionInput {
    pub windows: [Window; 2],
    pub sigma: [u16; 2],
    pub axis: u8,
    pub primary: bool,
    pub ring: bool,
    pub retain: bool,
    pub mode: u8,
    pub minimum: u32,
    pub minimum_multiplier: u8,
    pub radius: u8,
}
fn divide(a: f32, b: f32) -> f32 {
    if b == 0.0 && (a == 0.0 || a.is_nan()) {
        f32::NAN
    } else {
        a / b
    }
}
pub fn process(data: &[u8; 0x5b7], work: &[u8; 12], input: &DecisionInput) -> Result<u32, String> {
    if input.axis >= 2 {
        return Err("invalid free-axis decision".into());
    }
    let windows = &input.windows;
    let sigmas = input.sigma.map(u32::from);
    valid(windows)?;
    if !windows.iter().any(Window::present) {
        return Ok(0);
    }
    let both = windows.iter().all(Window::present);
    let mut chosen = if both {
        work[9] as usize
    } else {
        usize::from(!windows[0].present())
    };
    if chosen >= 2 || !windows[chosen].present() {
        return Err("invalid selected working bin".into());
    }
    let offset = work[0].wrapping_sub(windows[chosen].raw[44]) as usize;
    if offset >= 9 {
        return Ok(0);
    }
    if !both {
        let sign = if !windows[0].present() {
            0xbeef_i32
        } else {
            -0xbeef_i32
        };
        return Ok(
            (if u32::from(data[0x5b3]) * sigmas[chosen] * 2 < windows[chosen].powers[offset] {
                sign
            } else {
                -sign
            }) as u32,
        );
    }
    let powers = windows.each_ref().map(|w| w.powers[offset]);
    if !input.primary && (0..2).all(|i| powers[i] < u32::from(data[0x5b4]) * 2 * sigmas[i]) {
        return Ok(0);
    }
    if matches!(input.mode, 1 | 2)
        && input.ring
        && work[9] == 1
        && powers[1]
            < input
                .minimum
                .wrapping_mul(u32::from(input.minimum_multiplier))
    {
        let divisor = sigmas[0]
            * 2
            * if input.primary {
                u32::from(data[0x5b5])
            } else {
                1
            };
        return Ok(0_u32.wrapping_sub(if divisor != 0 { powers[0] / divisor } else { 0 }));
    }
    if !input.retain {
        chosen = usize::from(powers[0] <= powers[1]);
    }
    if !input.primary {
        let radius = input.radius as usize;
        let first = offset.saturating_sub(radius);
        let last = (offset + radius).min(9);
        let mut sums = [[0_i64; 2]; 2];
        let mut count = 0_u32;
        for i in first..=last {
            if (!windows[chosen].blocked[i] || data[0x5ad] != 0)
                && (i == offset || windows[chosen].powers[offset] >> 2 < windows[chosen].powers[i])
            {
                count += 1;
                for j in 0..2 {
                    sums[j][0] += windows[j].real(i);
                    sums[j][1] += windows[j].imag(i);
                }
            }
        }
        let values = [0, 1].map(|i| {
            ((sums[i][0] * sums[i][0] + sums[i][1] * sums[i][1]) as u32)
                / ((sigmas[i] * (count & 255) * 2) | 1)
        });
        return Ok(values[1].wrapping_sub(values[0]));
    }
    let values = [0, 1].map(|i| {
        if sigmas[i] != 0 {
            powers[i] / (sigmas[i] * 2)
        } else {
            0
        }
    });
    let signed = values[1].wrapping_sub(values[0]) as i32;
    let chosen = usize::from(signed < 1);
    let denominator = divide(
        powers[chosen] as f32,
        (sigmas[chosen] * u32::from(data[0x5b2])) as f32,
    );
    Ok((divide(signed as f32, denominator) as i32) as u32)
}
