//! Edge-model selection and pre-solver amplitude policy.
use crate::snapshot::*;
use crate::support_state::antenna;
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EdgeSamples {
    pub low: bool,
    pub high: bool,
    pub offset: u8,
    pub tip: [i32; 2],
    pub cross_tip: [i32; 3],
    pub ring: [i32; 3],
    pub far_ring: u8,
}
pub fn samples(ant: u8, lower: u8, upper: u8, tip: u8, ring: u8) -> EdgeSamples {
    let distance = ant.wrapping_sub(lower) as i8 as i32;
    let center = i32::from(ant) - i32::from(tip) + 4;
    let low = distance < 2;
    let offset = if low {
        -distance
    } else {
        i32::from(upper) - i32::from(ant)
    };
    let neighbor = if low { 1 - distance } else { offset - 1 };
    let rl = i32::from(ring) - i32::from(lower);
    let rh = i32::from(upper) - i32::from(ring);
    let (ro, far) = if rl as i8 > 3 {
        (rh, rh + 3)
    } else {
        (-rl, 5 - rl)
    };
    let c = center as i8 as i32;
    let rs = ro as i8 as i32 + 3;
    EdgeSamples {
        low,
        high: !low,
        offset: offset as u8,
        tip: [offset as i8 as i32 + c, (neighbor + center) as u8 as i32],
        cross_tip: [c - 1, c, c + 1],
        ring: [rs, rs + 1, rs + 2],
        far_ring: far as u8,
    }
}
pub fn refresh(ant: u8, lower: u8, upper: u8, method: u32) -> Result<bool, String> {
    if lower > upper {
        return Err("Invalid resolved antenna bounds or method".into());
    }
    let (a, l, u) = (i32::from(ant), i32::from(lower), i32::from(upper));
    Ok([6, 7].contains(&method) && (l <= a && a <= l + 1 || u - 1 <= a && a <= u))
}
pub struct Topology<'a> {
    pub regions: &'a [[u8; 4]],
    pub stitched: u32,
    pub lookup: &'a [u8],
    pub flip: [u8; 2],
    pub swap: u8,
}
impl Topology<'_> {
    pub fn area(&self, current: [u8; 2], reference: [u8; 2]) -> Result<u32, String> {
        let near = |pair: [u8; 2], margin: u8| -> Result<bool, String> {
            for axis in 0..2 {
                if antenna(
                    axis,
                    pair[axis as usize],
                    margin,
                    self.regions,
                    self.stitched,
                    self.lookup,
                    [0, 0],
                    0,
                )?
                .0
                {
                    return Ok(true);
                }
            }
            Ok(false)
        };
        Ok(if near(current, 0)? {
            2
        } else if near(current, 1)? || near(reference, 1)? && near(current, 3)? {
            1
        } else {
            0
        })
    }
    pub fn edge_model(&self, current: [u8; 2], reference: [u8; 2]) -> Result<(u32, u32), String> {
        let mut border = 4;
        for (axis, pair) in [(0, current), (0, reference), (1, current), (1, reference)] {
            let (near, b) = antenna(
                axis,
                pair[axis as usize],
                1,
                self.regions,
                self.stitched,
                self.lookup,
                self.flip,
                self.swap,
            )?;
            if near {
                border = b.ok_or("near edge without border")?;
                break;
            }
        }
        Ok((if [1, 3].contains(&border) { 3 } else { 2 }, border))
    }
}
#[allow(clippy::too_many_arguments)]
pub fn amplitude(
    data: &mut [u8; 0xd70],
    profile: &[u8],
    config: &[u8],
    axis: usize,
    bins: [usize; 4],
    flags: [u8; 4],
    vendor: u8,
    stitched: u8,
) -> Result<u32, String> {
    let mode = u32at(data, 0xf0) as usize;
    if axis > 1 || bins.iter().any(|v| *v >= 9) || mode > 255 {
        return Err("unbounded amplitude inputs".into());
    }
    let index = mode * 6 + usize::from(vendor) * 2;
    if profile.len() < 0x106 + index || config.len() < 0x972 + index {
        return Err("truncated amplitude configuration".into());
    }
    let stitched = stitched & 1 != 0;
    let base = axis * 0x24 + if stitched { 0x1f8 } else { 0x168 };
    let root = |i: usize| (f64::from(u32at(data, base + i * 4) as f32).sqrt() as f32) as u32;
    let [mut a, mut b, mut c, mut d] = bins.map(root);
    let center = root(4);
    let old = |off| u16at(profile, off + index) as u32;
    let new = |off| u16at(config, off + index) as u32;
    let mut result = 2;
    let mut changed = || {
        let count = u32at(data, 0xa0).wrapping_add(1);
        put32(data, 0xa0, count);
        result = 1;
    };
    let [f0, f1, f2, f3] = flags.map(|v| v & 1 != 0);
    let cap = old(0x8c);
    if !(d == 0 && stitched) && old(0x80) < d && f3 {
        changed();
        d = cap;
    }
    if !(b == 0 && stitched) && f1 {
        if b < old(0xa4) && old(0x98) <= center.wrapping_sub(a) {
            b = new(0x8e4);
            changed();
        }
        if b < old(0xc8) && old(0xbc) <= center.wrapping_sub(a) {
            b = new(0x8f8);
            changed();
        }
        if b < old(0xe0) {
            b = new(0x90c);
            changed();
        }
    }
    if (f1 || f3) && (!stitched || (d != 0 && b != 0)) && b.wrapping_sub(d) <= old(0x104) {
        if cap < d && f3 {
            changed();
            d = cap;
        }
        if f1 {
            b = d + new(0x920);
            changed();
        }
    }
    if !(stitched && (c == 0 || b == 0)) {
        if old(0xec) < a.wrapping_sub(b) && f2 {
            if c < old(0xb0) {
                c = new(0x934);
                changed();
            }
            if old(0xd4) < c {
                c = new(0x948);
                changed();
            }
        }
        if !(c == 0 && stitched) && f0 {
            if a < old(0x74) {
                a = new(0x95c);
                changed();
            }
            if a.wrapping_sub(c) < old(0xf8) {
                a = c + new(0x970);
                changed();
            }
        }
    }
    if config[0x4e1] == 0 {
        for (i, v) in bins.into_iter().zip([a, b, c, d]) {
            put32(data, base + i * 4, v.wrapping_mul(v));
        }
    }
    Ok(result)
}
