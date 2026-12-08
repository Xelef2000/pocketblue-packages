//! Bit decisions when both axes are blocked.
use crate::magnitude_free::{DecisionInput, Window};
use crate::snapshot::*;
pub fn process(data: &[u8; 0x5b7], work: &[u8; 24], input: &DecisionInput) -> Result<u32, String> {
    let axis = u32at(work, 4) as u8;
    if axis >= 2 {
        return Err("invalid blocked axis".into());
    }
    let windows = &input.windows;
    if windows.iter().any(|w| w.index != 255 && w.index >= 16) {
        return Err("magnitude DFT outside recorded window".into());
    }
    let present = |w: &Window| w.index != 255;
    if !windows.iter().any(present) {
        return Ok(0);
    }
    let both = windows.iter().all(present);
    let chosen = if both {
        work[9] as usize
    } else {
        usize::from(!present(&windows[0]))
    };
    if chosen >= 2 {
        return Err("invalid blocked working bin".into());
    }
    let offset = work[0].wrapping_sub(windows[chosen].raw[44]) as usize;
    if offset >= 9 {
        return Ok(0);
    }
    let denominators = [u32at(work, 12), u32at(work, 16)];
    if !both {
        let sign = if chosen == 1 { 0xbeef_i32 } else { -0xbeef_i32 };
        return Ok(
            (if denominators[chosen].wrapping_mul(u32::from(data[0x5b3]))
                < windows[chosen].powers[offset]
            {
                sign
            } else {
                -sign
            }) as u32,
        );
    }
    let powers = windows.each_ref().map(|w| w.powers[offset]);
    if (0..2).all(|i| powers[i] < u32::from(data[0x5ae]) * 2 * u32::from(input.sigma[i])) {
        return Ok(0);
    }
    if work[9] == 1
        && matches!(input.mode, 1 | 2)
        && input.ring
        && input
            .minimum
            .wrapping_mul(u32::from(input.minimum_multiplier))
            > powers[1]
    {
        return Ok(0_u32.wrapping_sub(if denominators[0] != 0 {
            powers[0] / denominators[0]
        } else {
            0
        }));
    }
    if denominators.contains(&0) {
        return Ok(0);
    }
    Ok((powers[1] / denominators[1]).wrapping_sub(powers[0] / denominators[0]))
}

#[derive(Clone, Copy, Debug)]
pub struct CompensationRequest {
    pub axis: u8,
    pub antenna: u8,
    pub which: u8,
    pub local: bool,
}
pub trait Compensator {
    fn apply(
        &mut self,
        data: &mut [u8; 0x5b7],
        value: &mut u32,
        request: CompensationRequest,
    ) -> Result<u8, String>;
}
pub struct SearchInput {
    pub mode: u8,
    pub indices: [u8; 2],
    pub masks: [u32; 2],
    pub noise_enabled: bool,
    pub sigma: [[u16; 2]; 2],
    pub powers: [[u32; 2]; 2],
    pub noise: [[u16; 2]; 2],
    pub starts: [[u8; 2]; 2],
    pub peaks: [[u8; 2]; 2],
}
#[derive(Clone, Copy, Default)]
struct Candidate {
    axis: usize,
    which: usize,
    offset: u8,
    value: u32,
    code: u8,
}
pub fn search(
    data: &mut [u8; 0x5b7],
    work: &mut [u8; 24],
    state: &mut u32,
    scratch: &mut u32,
    input: &SearchInput,
    compensator: &mut impl Compensator,
) -> Result<bool, String> {
    if input.indices.contains(&255) {
        return Ok(false);
    }
    if input.indices.iter().any(|v| *v >= 16) {
        return Err("blocked candidate outside DFT window".into());
    }
    let shifted = input
        .indices
        .map(|v| v.wrapping_add(crate::magnitude_helpers::slice_offset(input.mode)));
    if shifted.iter().any(|v| *v >= 16) {
        return Err("blocked candidate outside correlation table".into());
    }
    let local = [0, 1].map(|a| {
        [0, 1].map(|j| input.noise_enabled && (input.masks[a] >> (shifted[j] & 31)) & 1 != 0)
    });
    let mut candidates = [Candidate::default(); 4];
    let mut count = 0;
    for (axis, local_axis) in local.iter().enumerate() {
        if u32at(data, 0x5a4) == axis as u32 {
            continue;
        }
        for (which, is_local) in local_axis.iter().enumerate() {
            if u32::from(input.sigma[axis][which]) * u32::from(data[0x5ae]) * 2
                >= input.powers[axis][which]
            {
                continue;
            }
            let peak = input.peaks[axis][which];
            let offset = peak.wrapping_sub(input.starts[axis][which]);
            let noise = u32::from(input.noise[axis][which]);
            *scratch = noise.wrapping_mul(noise).wrapping_mul(2) / 9;
            let code = compensator.apply(
                data,
                scratch,
                CompensationRequest {
                    axis: axis as u8,
                    antenna: peak,
                    which: which as u8,
                    local: *is_local,
                },
            )?;
            candidates[count] = Candidate {
                axis,
                which,
                offset,
                value: *scratch,
                code,
            };
            count += 1;
        }
    }
    if count == 0 {
        return Ok(false);
    }
    let mut best = 0.0_f32;
    for candidate in &candidates[..count] {
        let Candidate {
            axis,
            which,
            offset,
            value,
            code,
        } = *candidate;
        let denominator = value.wrapping_add(1) as f32;
        let numerator = input.powers[axis][which] as f32;
        let score = if numerator == 0.0 && denominator == 0.0 {
            f32::NAN
        } else {
            numerator / denominator
        };
        if best.partial_cmp(&score) != Some(std::cmp::Ordering::Less) {
            continue;
        }
        work[8] = shifted[which];
        put32(work, 4, axis as u32);
        work[9] = which as u8;
        put32(work, 12 + which * 4, value);
        work[20 + which] = code;
        let peak = input.starts[axis][which].wrapping_add(offset);
        work[0] = peak;
        work[1] = offset;
        let other = 1 - which;
        let noise = u32::from(input.noise[axis][other]);
        let mut value = noise.wrapping_mul(noise).wrapping_mul(2) / 9;
        put32(work, 12 + other * 4, value);
        let result = compensator.apply(
            data,
            &mut value,
            CompensationRequest {
                axis: axis as u8,
                antenna: peak,
                which: other as u8,
                local: local[axis][other],
            },
        );
        put32(work, 12 + other * 4, value);
        let code = result?;
        work[20 + other] = code;
        *state = 2;
        best = score;
    }
    Ok(true)
}

/// Native compensation provider for one ring selection. Calibration is loaded
/// once by the owner; no pointer lookup or external callback occurs here.
pub struct CalibratedCompensator {
    pub template: crate::magnitude_compensation::Input,
    pub sigma: [[u16; 2]; 2],
    pub blocked: [[bool; 256]; 2],
    pub powers: [[[u32; 2]; 2]; 2],
    pub thresholds: [u32; 2],
}
impl Compensator for CalibratedCompensator {
    fn apply(
        &mut self,
        data: &mut [u8; 0x5b7],
        value: &mut u32,
        request: CompensationRequest,
    ) -> Result<u8, String> {
        let axis = request.axis as usize;
        let which = request.which as usize;
        if axis >= 2 || which >= 2 {
            return Err("invalid magnitude compensation axis/bin".into());
        }
        let mut input = self.template.clone();
        input.axis = request.axis;
        input.antenna = request.antenna;
        input.which = request.which;
        input.local = request.local;
        input.sigma = self.sigma[axis][which];
        input.free = !self.blocked[axis][request.antenna as usize];
        input.powers = self.powers[axis][which];
        input.jnr_threshold = self.thresholds[axis];
        crate::magnitude_compensation::compensate(data, value, &input)
    }
}
