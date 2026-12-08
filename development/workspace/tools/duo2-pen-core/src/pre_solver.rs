//! Phase consistency and pre-solver interference heuristics.
use crate::{signal_clean::Topology, snapshot::*, tip};
pub struct Phase {
    pub bins: [usize; 4],
    pub flags: [u8; 4],
    pub axis: usize,
    pub transmitter: usize,
    pub selector: u8,
    pub peak: u8,
    pub threshold: u32,
    pub angle: f32,
}
pub fn phase(data: &mut [u8; 0xd70], raw: &[u8; 0x600], q: &Phase) -> Result<u32, String> {
    if q.axis > 1 || q.transmitter > 1 || q.bins.iter().any(|i| *i >= 9) {
        return Err("phase input outside two axes and nine bins".into());
    }
    if q.selector >= 16 {
        return Err("phase DFT selector outside bounded bank".into());
    }
    let base = usize::from(q.selector) * 0x30 + if q.axis == 0 { 0x300 } else { 0 };
    let peak = q.peak as i8;
    let center = raw[base + 0x2e] as i8;
    let delta = peak.wrapping_sub(center);
    let index = delta.wrapping_add(4);
    if !(0..9).contains(&index) {
        return Err("phase reference bin outside nine-bin window".into());
    }
    let components = |i: usize| [8, 0x1a].map(|off| u16at(raw, base + off + i * 2) as i16);
    let [x, y] = components(index as usize);
    let reference = tip::bearing(f64::from(x), f64::from(y))?;
    if delta.wrapping_add(2) as u8 > 4 || peak == -1 || center == -1 {
        let count = u16at(data, 0xd0).wrapping_add(1);
        put16(data, 0xd0, count);
        return Ok(0);
    }
    for (index, flag) in q.bins.iter().zip(q.flags) {
        if flag & 1 == 0 {
            continue;
        }
        let [x, y] = components(*index);
        let power = (i64::from(x) * i64::from(x) + i64::from(y) * i64::from(y)) as u32;
        if power < q.threshold {
            continue;
        }
        let mut difference = (tip::bearing(f64::from(x), f64::from(y))? - reference).abs();
        let wrap = 360.0 - difference;
        if wrap <= difference {
            difference = wrap;
        }
        if q.angle < difference {
            let count = u16at(data, 0xd2).wrapping_add(1);
            put16(data, 0xd2, count);
            return Ok(1);
        }
    }
    Ok(2)
}
#[allow(clippy::too_many_arguments)]
pub fn trend(
    data: &mut [u8; 0xd70],
    powers: [u32; 9],
    axis: usize,
    peak: u8,
    stitched: u8,
    puc: bool,
    topology: &Topology<'_>,
    threshold: u32,
) -> Result<u32, String> {
    if axis > 1 {
        return Err("invalid signal-trend axis".into());
    }
    let bounds = topology
        .bounds_at(axis, peak)
        .map_err(|_| "signal-trend region outside table".to_string())?;
    if bounds.is_some_and(|[l, h]| {
        let (p, l, h) = (i32::from(peak), i32::from(l), i32::from(h));
        stitched & 1 == 0 && (l <= p && p <= l + 2 || h - 2 <= p && p <= h)
    }) {
        return Ok(2);
    }
    let offset = if u32at(data, axis * 0x24 + 0x174) < u32at(data, axis * 0x24 + 0x17c) {
        6
    } else {
        2
    };
    let root = |v: u32| (f64::from(v as f32).sqrt() as f32) as u32;
    let mut result = 2;
    if root(powers[offset]) > threshold || root(powers[6]) > threshold {
        let count = u32at(data, 0xa4).wrapping_add(1);
        put32(data, 0xa4, count);
        put32(data, 0xe8, 6);
        put32(data, 0xec, 6);
        result = 0;
    }
    if u32at(data, 0xe8 + axis * 4) == 4 || puc || powers[2] <= powers[3] && powers[6] <= powers[5]
    {
        return Ok(result);
    }
    put32(data, 0xe8, 5);
    put32(data, 0xec, 5);
    Ok(0)
}

pub struct Config<'a> {
    pub topology: Topology<'a>,
    pub profile: &'a [u8],
    pub settings: &'a [u8],
}
pub fn per_axis(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2b8],
    raw: &[u8; 0x600],
    axis: usize,
    peak: u8,
    stitched: u8,
    cfg: &Config<'_>,
) -> Result<u32, String> {
    if axis > 1 {
        return Err("invalid heuristic axis".into());
    }
    let bounds = cfg
        .topology
        .bounds_at(axis, peak)
        .map_err(|_| "heuristic region outside table".to_string())?;
    if bounds.is_some_and(|[l, h]| {
        let (p, l, h) = (i32::from(peak), i32::from(l), i32::from(h));
        stitched & 1 == 0 && (l <= p && p <= l + 2 || h - 2 <= p && p <= h)
    }) {
        return Ok(2);
    }
    if cfg.settings.len() < 0xb18 {
        return Err("truncated pre-solver settings".into());
    }
    if data[0xd68] == 0 {
        let base = axis * 0x24 + if stitched & 1 != 0 { 0x1f8 } else { 0x168 };
        let powers = std::array::from_fn(|i| u32at(data, base + i * 4));
        let puc = source[0x41 + axis] != 0 && source[0x45 + axis] == 0;
        let result = trend(
            data,
            powers,
            axis,
            peak,
            stitched,
            puc,
            &cfg.topology,
            u32at(cfg.settings, 0x97c),
        )?;
        if result != 2 {
            return Ok(result);
        }
    }
    let right = u32at(data, axis * 0x24 + 0x174) < u32at(data, axis * 0x24 + 0x17c);
    let (bins, offsets) = if right {
        ([5, 3, 6, 2], [1, -1, 2, -2])
    } else {
        ([3, 5, 2, 6], [-1, 1, -2, 2])
    };
    let flags =
        offsets.map(|off| source[((0x4d + axis * 0x120) as i32 + i32::from(peak) + off) as usize]);
    if u32at(data, 0xf0) > 255 {
        return Err("unbounded amplitude profile mode".into());
    }
    let result = crate::selection::amplitude(
        data,
        cfg.profile,
        cfg.settings,
        axis,
        bins,
        flags,
        source[0x2b7],
        stitched,
    )?;
    if result != 2 {
        return Ok(result);
    }
    phase(
        data,
        raw,
        &Phase {
            bins,
            flags,
            axis,
            transmitter: 0,
            selector: source[0x2b1 + axis],
            peak,
            threshold: u32at(cfg.settings, 0xb08),
            angle: f32at(cfg.settings, 0xb0c),
        },
    )
}
pub fn run(
    data: &mut [u8; 0xd70],
    source: &mut [u8; 0x2b8],
    raw: &[u8; 0x600],
    peaks: [u8; 2],
    stitched: u8,
    cfg: &Config<'_>,
) -> Result<u32, String> {
    let mut result = 2;
    for (axis, peak) in peaks.into_iter().enumerate() {
        let current = per_axis(data, source, raw, axis, peak, stitched, cfg)?;
        if current == 1 {
            data[0x938 + axis] = data[0x938 + axis].max(10);
            for (offset, value) in [(0x41, 1), (0x43, 1), (0x45, 0), (0x47, 0)] {
                source[offset + axis] = value;
            }
            if cfg.settings[0x4e1] == 0 && u32at(data, 0xe8 + axis * 4) == 2 {
                put32(data, 0xe8 + axis * 4, 1);
            }
        }
        if current != 2 {
            result = current;
        }
    }
    Ok(result)
}
pub struct RingValidation {
    pub tip: [f64; 2],
    pub ring: [f64; 2],
    pub peaks: [u8; 2],
    pub deltas: [i8; 2],
    pub tolerance: f32,
    pub threshold: u32,
    pub angle: f32,
}
pub fn ring_validation(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2b8],
    raw: &[u8; 0x600],
    q: &RingValidation,
) -> Result<u32, String> {
    if q.tip
        .iter()
        .zip(q.ring)
        .any(|(x, y)| f64::from(q.tolerance) < (*x - y).abs())
    {
        return Ok(1);
    }
    for axis in 0..2 {
        let center = i32::from(q.deltas[axis]) + 4;
        let neighbors = [center - 2, center - 1, center + 1, center + 2];
        if neighbors.iter().any(|i| !(0..9).contains(i)) {
            return Err("ring phase neighbors outside nine bins".into());
        }
        let bins = neighbors.map(|i| i as usize);
        let flags = bins.map(|i| source[0x4d + axis * 0x120 + i]);
        let result = phase(
            data,
            raw,
            &Phase {
                bins,
                flags,
                axis,
                transmitter: 1,
                selector: source[0x2b3 + axis],
                peak: q.peaks[axis],
                threshold: q.threshold,
                angle: q.angle,
            },
        )?;
        if result != 2 {
            return Ok(axis as u32 + 2);
        }
    }
    Ok(0)
}
