//! Auxiliary interpolation and corner subtraction, with bounded antenna topology.
use crate::snapshot::*;
#[derive(Clone, Copy)]
pub struct Topology<'a> {
    pub bounds: [[u8; 2]; 2],
    pub stitched: bool,
    pub regions: &'a [[u8; 2]],
    pub antenna_regions: &'a [u8],
}
impl Topology<'_> {
    pub fn bounds_at(&self, axis: usize, antenna: u8) -> Result<Option<[u8; 2]>, String> {
        let bounds = self.bounds[axis];
        if axis == 1 && self.stitched && bounds[1] < antenna && self.regions.len() > 1 {
            let region = self
                .antenna_regions
                .get(antenna as usize)
                .copied()
                .unwrap_or(255);
            if region == 255 {
                return Ok(None);
            }
            return self
                .regions
                .get(region as usize)
                .copied()
                .map(Some)
                .ok_or_else(|| "cleaning region outside table".into());
        }
        Ok(Some(bounds))
    }
}
pub struct Request {
    pub axis: usize,
    pub transmitter: usize,
    pub selector: u8,
    pub center: u8,
    pub radius: u8,
    pub background: usize,
    pub auxiliary: bool,
}
pub fn run(
    aux: &mut [u8; 0xe78],
    topology: &Topology<'_>,
    request: &Request,
) -> Result<Option<u8>, String> {
    let Request {
        axis,
        transmitter,
        selector,
        center,
        radius,
        background,
        auxiliary,
    } = *request;
    if axis > 1 || transmitter > 1 {
        return Err("invalid cleaning axis/transmitter".into());
    }
    if selector >= 16 {
        return Err("cleaning selector outside bounded bank".into());
    }
    let window = selector as usize * 0x30 + if axis == 0 { 0x300 } else { 0 };
    let power = axis * 0x24 + if transmitter == 0 { 0x740 } else { 0x788 };
    let other = axis * 0x24 + if transmitter == 0 { 0x7d0 } else { 0x818 };
    let first = i32::from(center) - i32::from(radius) + 1;
    let last = i32::from(center) + i32::from(radius) - 1;
    let (mut baseline, increments, vector_count) = if auxiliary {
        let antenna = center.wrapping_add(aux[window + 0x2e]).wrapping_sub(4);
        let bounds = topology.bounds_at(axis, antenna)?;
        let reach = i32::from(radius.wrapping_sub(1));
        let near = bounds.is_some_and(|[low, high]| {
            let (a, l, h) = (i32::from(antenna), i32::from(low), i32::from(high));
            (l <= a && a <= l + reach) || (h - reach <= a && a <= h)
        });
        if center >= 9 || near {
            return Ok(Some(0));
        }
        if first > last {
            return Ok(Some(1));
        }
        let left = i32::from(center) - i32::from(radius);
        let right = i32::from(center) + i32::from(radius);
        if left < 0 || right >= 9 {
            return Err("auxiliary interpolation endpoints outside nine bins".into());
        }
        let baseline =
            [8, 0x1a].map(|off| f64::from(u16at(aux, window + off + left as usize * 2) as i16));
        let increments =
            [8, 0x1a].map(|off| f64::from(u16at(aux, window + off + right as usize * 2) as i16));
        (
            baseline,
            [
                (increments[0] - baseline[0]) / f64::from(radius * 2),
                (increments[1] - baseline[1]) / f64::from(radius * 2),
            ],
            0,
        )
    } else {
        if first > last {
            return Ok(None);
        }
        if first < 0 || last >= 9 || background >= 9 {
            return Err("corner subtraction outside nine bins".into());
        }
        (
            [8, 0x1a].map(|off| f64::from(u16at(aux, window + off + background * 2) as i16)),
            [0.0; 2],
            if radius > 4 {
                (last - first + 1) / 4 * 4
            } else {
                0
            },
        )
    };
    for index in first..=last {
        let mut squared = 0_i64;
        for (part, off) in [8, 0x1a].iter().enumerate() {
            baseline[part] += increments[part];
            let offset = window + off + index as usize * 2;
            let difference = f64::from(u16at(aux, offset) as i16) - baseline[part];
            let value = (difference + if difference > 0.0 { 0.5 } else { -0.5 }) as i64;
            put16(aux, offset, value as u16);
            let value = if index - first < vector_count {
                i64::from(value as i16)
            } else {
                value
            };
            squared += value * value;
        }
        put32(aux, power + index as usize * 4, squared as u32);
        if !auxiliary {
            put32(aux, other + index as usize * 4, squared as u32);
        }
    }
    Ok(if auxiliary { Some(1) } else { None })
}

pub struct FlowConfig<'a> {
    pub topology: Topology<'a>,
    pub flip_axes: [bool; 2],
    pub swap_axes: bool,
    pub force_tip: bool,
    pub ring: bool,
}
fn edge(topology: &Topology<'_>, axis: usize, antenna: u8) -> Result<bool, String> {
    Ok(topology
        .bounds_at(axis, antenna)
        .map_err(|_| "clean-flow region outside table".to_string())?
        .is_some_and(|bounds| bounds.contains(&antenna)))
}
fn near_border(
    cfg: &FlowConfig<'_>,
    axis: usize,
    antenna: u8,
) -> Result<(bool, Option<usize>), String> {
    if cfg.topology.regions.is_empty() || cfg.topology.regions.len() > 32 {
        return Err("Unverified border region count".into());
    }
    let Some([low, high]) = cfg
        .topology
        .bounds_at(axis, antenna)
        .map_err(|_| "Region lookup outside supplied topology".to_string())?
    else {
        return Ok((false, None));
    };
    let (a, l, h) = (i32::from(antenna), i32::from(low), i32::from(high));
    let low = l <= a && a <= l + 1;
    let high = h - 1 <= a && a <= h;
    let (first, second) = if cfg.flip_axes[axis] {
        (high, low)
    } else {
        (low, high)
    };
    let logical = axis ^ usize::from(cfg.swap_axes);
    Ok((
        low || high,
        Some(if first {
            logical
        } else if second {
            logical + 2
        } else {
            4
        }),
    ))
}
fn subtract(
    aux: &mut [u8; 0xe78],
    source: &[u8; 0x2b5],
    axis: usize,
    transmitter: usize,
    background: usize,
    both: bool,
) -> Result<(), String> {
    let selector = source[0x2b1 + transmitter * 2 + axis];
    if selector >= 16 || background >= 9 {
        return Err("clean-flow window outside bounded bank".into());
    }
    let window = selector as usize * 0x30 + if axis == 0 { 0x300 } else { 0 };
    let baseline = [8, 0x1a].map(|off| i64::from(u16at(aux, window + off + background * 2) as i16));
    let cleaned = axis * 0x24 + if transmitter == 0 { 0x7d0 } else { 0x818 };
    let original = axis * 0x24 + if transmitter == 0 { 0x740 } else { 0x788 };
    let indices = if both { 1..8 } else { 0..9 };
    for index in indices {
        if !both && u32at(aux, cleaned + index * 4) == 0 {
            continue;
        }
        let mut squared = 0_i64;
        for (part, off) in [8, 0x1a].iter().enumerate() {
            let offset = window + off + index * 2;
            let difference = i64::from(u16at(aux, offset) as i16) - baseline[part];
            put16(aux, offset, difference as u16);
            squared += difference * difference;
        }
        put32(aux, cleaned + index * 4, squared as u32);
        if both {
            put32(aux, original + index * 4, squared as u32);
        }
    }
    Ok(())
}
pub fn flow(
    aux: &mut [u8; 0xe78],
    source: &[u8; 0x2b5],
    peaks: [u8; 2],
    enabled: &mut [u8; 2],
    cfg: &FlowConfig<'_>,
) -> Result<u8, String> {
    let mut changed = 0;
    for axis in 0..2 {
        if (source[0x41 + axis] != 0 && source[0x45 + axis] == 0) || cfg.force_tip {
            changed = 1;
            let center = aux[0xe60 + axis];
            let mut request = Request {
                axis,
                transmitter: 0,
                selector: source[0x2b1 + axis],
                center,
                radius: 3,
                background: 0,
                auxiliary: true,
            };
            if run(aux, &cfg.topology, &request)? == Some(0) {
                enabled[axis] = 0;
                let peak = peaks[axis];
                let background = if edge(&cfg.topology, axis, peak.wrapping_sub(2))? {
                    Some(usize::from(center) + 3)
                } else if edge(&cfg.topology, axis, peak.wrapping_add(2))? {
                    Some(usize::from(center).wrapping_sub(3))
                } else {
                    None
                };
                if let Some(background) = background {
                    request.auxiliary = false;
                    request.background = background;
                    run(aux, &cfg.topology, &request)?;
                } else {
                    let (near, border) = near_border(cfg, axis, peak)?;
                    if near {
                        subtract(
                            aux,
                            source,
                            axis,
                            0,
                            if border.unwrap() <= 1 { 7 } else { 1 },
                            false,
                        )?;
                    }
                }
            }
        }
        if cfg.ring && source[0x43 + axis] != 0 && source[0x47 + axis] == 0 {
            changed = 1;
            let request = Request {
                axis,
                transmitter: 1,
                selector: source[0x2b3 + axis],
                center: 4,
                radius: 4,
                background: 0,
                auxiliary: true,
            };
            if run(aux, &cfg.topology, &request)? == Some(0) {
                let peak = aux[0xe56 + axis];
                if edge(&cfg.topology, axis, peak.wrapping_sub(3))? {
                    subtract(aux, source, axis, 1, 8, true)?;
                } else if edge(&cfg.topology, axis, peak.wrapping_add(3))? {
                    subtract(aux, source, axis, 1, 0, true)?;
                } else {
                    let (near, border) = near_border(cfg, axis, peak)?;
                    if near {
                        subtract(
                            aux,
                            source,
                            axis,
                            1,
                            if border.unwrap() <= 1 { 7 } else { 1 },
                            false,
                        )?;
                    }
                }
            }
        }
    }
    Ok(changed)
}
