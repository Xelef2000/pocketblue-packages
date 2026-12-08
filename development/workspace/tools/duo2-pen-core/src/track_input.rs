//! Coordinate translation and track-input preparation with caller-supplied calibration.
use crate::snapshot::*;
pub struct Input {
    pub data: [u8; 0x1708],
    pub config: [u8; 0x280],
    pub scaled: bool,
    pub display: [u8; 0x58],
    pub offsets: [f32; 2],
    pub split: [u8; 0x90],
}
impl Input {
    pub fn translate(&self, xy: [i32; 2], relative: bool) -> Result<[i32; 2], String> {
        let axis = u32at(&self.data, 0x16bc) as usize;
        if axis > 1 {
            return Err("unsupported track split axis".into());
        }
        let mut values = xy.map(|v| v as f32);
        if !relative && self.config[0x245] != 0 {
            for (i, v) in values.iter_mut().enumerate() {
                *v += f32at(&self.display, 0x50 + i * 4);
            }
            if self.data[0x16e8] != 0 {
                let index = usize::from(
                    i64::from(u32at(&self.display, 0x20 + axis * 4) >> 1) < i64::from(xy[axis]),
                );
                let offset = (f64::from(self.offsets[index]) * 100.0) as f32;
                let selected = usize::from(self.data[0x16e9] != 0);
                values[selected] -= offset;
            }
        }
        if self.scaled {
            for (i, v) in values.iter_mut().enumerate() {
                *v *= f32at(&self.display, 0x38 + i * 4);
                if !relative {
                    *v += f32at(&self.display, 0x48 + i * 4);
                }
            }
        }
        Ok(values.map(|v| (f64::from(v) + 0.5) as i32))
    }
    pub fn prepare(&mut self, s: &[u8; 0x180], zero: &[u8; 0x4d]) -> Result<[u8; 0xb8], String> {
        let mut r = [0; 0xb8];
        r[4..0x5c].fill(255);
        for (dest, src, size) in [
            (0x6c, 0xa0, 4),
            (0x70, 0xb0, 1),
            (0x74, 0xb4, 4),
            (0x80, 0xbc, 1),
            (0x84, 0xd0, 4),
            (0x94, 0xa8, 8),
            (0x9c, 0xcc, 4),
            (0xa0, 0xee, 1),
            (0xa1, 0xe2, 1),
            (0xa2, 0xe3, 1),
            (0xa5, 0xf1, 4),
            (0xac, 0x160, 4),
            (0xb0, 0x179, 1),
            (0xb4, 0x174, 4),
        ] {
            r[dest..dest + size].copy_from_slice(&s[src..src + size]);
        }
        r[2..4].copy_from_slice(&zero[4..6]);
        r[0x78..0x80].copy_from_slice(&self.data[0x165c..0x1664]);
        r[0x88..0x8c].copy_from_slice(&zero[..4]);
        let denominator = (f64::from(f32at(s, 0x70)) * 100.0) as f32;
        if !denominator.is_finite() {
            return Err("invalid track timing scale".into());
        }
        let denominator = denominator as u32;
        put16(
            &mut r,
            0,
            if denominator != 0 {
                (u32at(&self.data, 0x1674) / denominator) as u16
            } else {
                0
            },
        );
        if s[0xee] != 0 {
            for i in 0..2 {
                let mut v = i32at(s, 0x88 + i * 4) as f32;
                if self.scaled {
                    v *= f32at(&self.display, 0x38 + i * 4);
                }
                put32(
                    &mut r,
                    0x5c + i * 4,
                    ((f64::from(v) + 0.5) as f32 as i32) as u32,
                );
            }
            if self.data[0x167d] == 0 {
                self.data[0x1680..0x1688].copy_from_slice(&r[0x5c..0x64]);
                self.data[0x167d] = 1;
            }
        }
        let state = u32at(&self.data, 0x1658);
        if i32at(s, 0xd0) < 2 && (u32at(s, 0xb4) != 11 || s[0xe6] != 0) {
            let accepted = u32at(s, 0xd8) == 1 || u32at(s, 0xcc) == 1 || [2, 3, 5].contains(&state);
            let valid;
            if accepted {
                valid = i32at(s, 0xc4) < 5;
                if valid {
                    let p = self.translate([i32at(s, 0x78), i32at(s, 0x7c)], false)?;
                    put32(&mut r, 0x54, p[0] as u32);
                    put32(&mut r, 0x58, p[1] as u32);
                    for index in 0..10 {
                        let p = self.translate(
                            [i32at(s, 0x20 + index * 8), i32at(s, 0x24 + index * 8)],
                            false,
                        )?;
                        put32(&mut r, 4 + index * 8, p[0] as u32);
                        put32(&mut r, 8 + index * 8, p[1] as u32);
                    }
                    r[0xa3] = 1;
                }
                r[0x8c..0x94].copy_from_slice(&s[0xc4..0xcc]);
                r[0x64..0x6c].copy_from_slice(&self.data[0x1680..0x1688]);
            } else {
                let p = self.translate([i32at(s, 0x80), i32at(s, 0x84)], false)?;
                put32(&mut r, 0x54, p[0] as u32);
                put32(&mut r, 0x58, p[1] as u32);
                valid = u32at(s, 0xc4) != 6;
                r[0xa3] = u8::from(valid);
                put32(&mut r, 0x8c, 4);
                put32(&mut r, 0x90, 4);
            }
            if valid {
                let x = i32at(&r, 0x54);
                let y = i32at(&r, 0x58);
                let margin = i32at(&self.data, 0x18);
                if i32at(&self.data, 0x10) < x.wrapping_sub(margin)
                    || x.wrapping_add(margin) < 0
                    || i32at(&self.data, 0x14) < y.wrapping_sub(margin)
                    || y.wrapping_add(margin) < 0
                {
                    r[0xa3] = 0;
                    put32(&mut r, 0x84, 3);
                    put32(&mut r, 0x88, 2);
                    r[0xa0] = 0;
                }
            }
        }
        if self.data[0x16b8] != 0 && [2, 5].contains(&state) && u32at(&r, 0x88) == 0 {
            put32(&mut r, 0x88, 2);
        }
        if s[0xe1] != 0 || s[0xe4] != 0 {
            r[0x70] = 7;
        }
        self.data[0x16c7] = self.data[0x16c6];
        if r[0xa3] != 0 {
            let axis = u32at(&self.data, 0x154c) as usize;
            if axis > 1 {
                return Err("unsupported report split axis".into());
            }
            let width = u16at(&self.data, 0x1548);
            let boundary = i32at(&self.split, 0x28 + axis * 4);
            let allowance = i32::from(u16at(&self.data, 0x16c4));
            let position = i32at(&r, 0x54 + axis * 4);
            self.data[0x16c6] = u8::from(
                width != 0
                    && boundary.wrapping_sub(allowance) <= position
                    && position
                        < boundary
                            .wrapping_add(i32::from(width))
                            .wrapping_add(allowance),
            );
        }
        if self.data[0x16c6] != 0 {
            let axis = u32at(&self.data, 0x16bc) as usize;
            if axis > 1 {
                return Err("unsupported track split axis".into());
            }
            let gap = i32at(&self.data, 0x16c0);
            let span = i32at(&self.data, 0x16ac + axis * 8)
                .wrapping_sub(i32at(&self.data, 0x16a8 + axis * 8));
            if gap != 0
                && span.wrapping_mul(2) <= i32at(&self.data, 0x10 + axis * 4).wrapping_sub(gap)
            {
                self.data[0x16b8] = 0;
            } else if self.data[0x16c7] == 0
                && f32::from(u16at(&self.config, 0x27e))
                    < f32at(&self.data, 0x12f0 + axis * 4).abs()
            {
                self.data[0x16b8] = 1;
            }
        } else if self.data[0x16c9] != 0 && self.data[0x16c8] == 0 {
            self.data[0x16b8] = 0;
        }
        r[0xa4] = self.data[0x16b8];
        Ok(r)
    }
    pub fn finish(&mut self, s: &[u8; 0x180]) {
        self.data[0x16ef] = s[0xf0];
        let types = [u32at(s, 0xa8), u32at(s, 0xac)];
        for (value, offset) in [(3, 0x16ec), (6, 0x16ed), (7, 0x16ee)] {
            if types.contains(&value) {
                self.data[offset] = 1;
                break;
            }
        }
    }
}

/// Complete track-input flow, preserving updates to the embedded track manager.
pub struct Allocation {
    pub report: [u8; 0xc8],
    pub alias: Option<usize>,
}
pub type FlowResult = (u32, Option<u32>, Option<[u8; 0xc8]>);
pub fn run(
    input: &mut Input,
    track_config: [u8; 0x30],
    source: &[u8; 0x180],
    zero: &[u8; 0x4d],
    current: &mut [u8; 0xc8],
    prepared: &mut [u8; 0xb8],
    allocate: impl FnOnce(&mut [u8; 0x1708]) -> Option<Allocation>,
) -> Result<FlowResult, String> {
    *prepared = input.prepare(source, zero)?;
    let mut track = crate::track::Track {
        data: input.data[0x1048..0x1090].try_into().unwrap(),
        config: track_config,
    };
    let mut alias = None;
    let result = track.update(prepared, current, || {
        allocate(&mut input.data).map(|allocated| {
            alias = allocated.alias;
            allocated.report
        })
    });
    if let (Some(offset), Some(report)) = (alias, result.2.as_ref()) {
        input
            .data
            .get_mut(offset..offset.checked_add(0xc8).ok_or("report alias overflow")?)
            .ok_or("report alias outside track state")?
            .copy_from_slice(report);
    }
    input.data[0x1048..0x1090].copy_from_slice(&track.data);
    input.finish(source);
    Ok(result)
}
