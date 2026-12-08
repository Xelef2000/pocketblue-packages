//! Tracker edge prediction, history consumption and native-coordinate output.
use crate::detection::{float, put32, putf, u16at, u32at};
use crate::tracker_store::{Record, Store};
use crate::transition::inside;
#[derive(Clone)]
pub struct ReportProfile {
    pub pitch: [f32; 2],
    pub scale: [f32; 2],
    pub swapped: bool,
    pub maximum: usize,
    pub split_disabled: bool,
    pub topology: u8,
    pub axis: usize,
    pub geometry: [u32; 6],
    pub gap: f32,
}
pub struct Profile {
    pub reports: ReportProfile,
    pub margin: f32,
    pub movement_threshold: f32,
    pub bounds: [[f32; 2]; 20],
    pub virtual_regions: [Option<[f32; 5]>; 20],
    pub geometries: [[u32; 6]; 20],
}
pub struct Reports {
    pub data: [u8; 484],
    pub gaps: [u32; 5],
}
impl Default for Reports {
    fn default() -> Self {
        Self {
            data: [0; 484],
            gaps: [0; 5],
        }
    }
}
fn forward(
    t: &Record,
    bounds: [f32; 2],
    mut margin: f32,
    mut movement: f32,
    source: u8,
) -> (bool, [f32; 2]) {
    let (x, y) = (float(t, 0), float(t, 4));
    let (px, py) = (float(t, 0x20), float(t, 0x24));
    let [width, height] = bounds;
    let dx = px - x;
    let dy = py - y;
    let ax = dx.abs();
    let ay = dy.abs();
    let mut output = [0.; 2];
    if source == 1 {
        margin *= 3.;
        movement *= 0.25;
    }
    let near = (margin + py >= height && y != height)
        || (py <= margin && y != 0.)
        || (px <= margin && x != 0.)
        || (margin + px >= width && x != width);
    if !near {
        return (false, output);
    }
    if float(t, 0x1e0) - float(t, 0x1d8) < 8. && float(t, 0x1e4) - float(t, 0x1dc) < 8. {
        return (false, output);
    }
    let floor = if u32at(t, 0xd4) == 3 { -2. } else { 0. };
    let mx = float(t, 0x38) - float(t, 0x28);
    let my = float(t, 0x3c) - float(t, 0x2c);
    let mut left = false;
    if px < floor || (movement <= -mx && px <= margin) {
        let candidate = if ax == 0. { y } else { y + (dy / ax) * x };
        output = [0., candidate];
        left = 0. <= candidate && candidate <= height;
    }
    if px > width - floor || (mx >= movement && px >= width - margin) {
        let candidate = if ax == 0. {
            y
        } else {
            y + (dy / ax) * (width - x)
        };
        output = [width, candidate];
        if left || (0. <= candidate && candidate <= height) {
            return (true, output);
        }
    } else if left {
        return (true, output);
    }
    if py < floor || (movement <= -my && py <= margin) {
        output = [if ay == 0. { x } else { x + (dx / ay) * y }, 0.];
    } else {
        if py <= height - floor && (my < movement || py < height - margin) {
            return (false, output);
        }
        output = [
            if ay == 0. {
                x
            } else {
                x + (dx / ay) * (height - y)
            },
            height,
        ];
    }
    (true, output)
}
#[allow(clippy::too_many_arguments)]
pub fn fix(
    store: &mut Store,
    index: usize,
    bounds: [f32; 2],
    margin: f32,
    movement: f32,
    source: u8,
    previous_source: u8,
    virtual_region: Option<[f32; 5]>,
) -> Result<(bool, &'static str), &'static str> {
    let status = store.status(index);
    let mut closed = false;
    let t = &mut store.records[index];
    t.copy_within(0..8, 8);
    let route = if matches!(status, 2 | 3) && t[0x10d] == 1 && t[0x154] == 0 {
        "backward"
    } else if !matches!(status, 3 | 5) {
        "idle"
    } else if t[0x148] == 1 {
        "virtual"
    } else {
        "forward"
    };
    let mut check_virtual = false;
    if route == "backward" {
        let history = &mut store.histories[index];
        if history.is_empty() {
            t[0x10d] = 3;
        } else {
            let phase = t[0x10f];
            t[0x10f] ^= 1;
            if phase != 0 && status == 2 {
                if history.len() >= 4096 {
                    return Err("Backward history capacity");
                }
                history.push_back(t[8..16].try_into().unwrap());
            }
            t[8..16].copy_from_slice(&history.pop_front().unwrap());
            if history.is_empty() {
                t[0x10d] = 3;
            }
        }
    } else if route == "virtual" {
        t[0x148] = 0;
        check_virtual = true;
    } else if route == "forward" {
        let (accepted, candidate) = forward(t, bounds, margin, movement, source);
        if accepted {
            for offset in [0, 8] {
                putf(t, offset, candidate[0]);
                putf(t, offset + 4, candidate[1]);
            }
            t[0x148] = 1;
            if status != 5 {
                closed = true;
            }
        } else if status == 5 {
            if t[0xd8] == 1 {
                t[0xd8] = 0;
                t[0x148] = 1;
            }
            check_virtual = true;
        }
    }
    if check_virtual
        && inside([float(t, 0x40), float(t, 0x44)], virtual_region)
        && matches!(u32at(t, 0x14c), 1 | 2)
    {
        t[0x148] = 1;
    }
    if closed {
        store.set_status(index, 5, previous_source);
    }
    Ok((closed, route))
}
fn split(
    t: &mut Record,
    r: &mut [u8; 24],
    p: &ReportProfile,
    geometry: [u32; 6],
) -> Result<bool, &'static str> {
    if p.axis > 1 {
        return Err("Invalid split profile axis");
    }
    if p.split_disabled || p.topology != 2 || p.geometry[p.axis] != p.geometry[p.axis + 4] {
        return Ok(true);
    }
    let mode = u32at(t, 0x198);
    let axis = u32at(t, 0x1c8) as usize;
    if axis > 1 {
        return Err("Invalid track split axis");
    }
    let width = u16at(t, 0x1c6) as u32;
    let edge = geometry[axis + 2];
    let mut current = t[0x1c2];
    if mode == 2 {
        let value = float(t, 0x38 + axis * 4) * 100.;
        current = u8::from(
            edge.wrapping_sub(400) as f32 <= value
                && value < (edge.wrapping_add(width).wrapping_add(400) as f32),
        );
        t[0x1c3] = t[0x1c2];
        t[0x1c2] = current;
    }
    if current != 0 && t[0x1c3] == 0 && float(t, 0x58 + axis * 4).abs() > 10. {
        t[0x188] = 1;
    } else if t[0x1c5] != 0 && t[0x1c4] == 0 {
        t[0x188] = 0;
    }
    let offset = (p.axis ^ usize::from(p.swapped)) * 4;
    let value = float(r, offset);
    let mapped = mode == 2 && edge as f32 <= value && value < (edge.wrapping_add(width) as f32);
    let mut keep = true;
    if mapped {
        let lift = r[20];
        if u32at(t, 0x14c) == 0 || (lift == 0 && t[0x188] == 0) {
            keep = false;
        } else {
            r.copy_from_slice(&t[0x170..0x188]);
            if lift != 0 {
                r[20] = 1;
            }
        }
        t[0x1c5] = t[0x1c4];
        t[0x1c4] = 1;
    } else {
        let boundary = p.gap + p.geometry[p.axis + 2] as f32;
        if value > boundary {
            putf(r, offset, value - p.gap);
        }
        t[0x1c5] = t[0x1c4];
        t[0x1c4] = 0;
        t[0x170..0x188].copy_from_slice(r);
    }
    Ok(keep)
}
pub fn assemble(
    store: &mut Store,
    reports: &mut Reports,
    p: &ReportProfile,
    geometries: &[[u32; 6]; 20],
    sequence: u16,
    previous_source: u8,
) -> Result<(), &'static str> {
    reports.data[0] = 0;
    for index in store.order.clone() {
        let mut status = store.status(index);
        if store.records[index][0x154] != 0 || !matches!(status, 2..=5) {
            continue;
        }
        let forced = store.records[index][0x156] == 0;
        if forced {
            store.set_status(index, 5, previous_source);
            store.active = store.active.wrapping_sub(1);
            store.records[index].copy_within(16..24, 8);
            status = 5;
        }
        let start = 4 + reports.data[0] as usize * 24;
        if start + 24 > reports.data.len() {
            return Err("Tracker output capacity");
        }
        let mut report: [u8; 24] = reports.data[start..start + 24].try_into().unwrap();
        let t = &mut store.records[index];
        for output in 0..2 {
            let axis = if p.swapped { 1 - output } else { output };
            putf(
                &mut report,
                output * 4,
                float(t, 8 + axis * 4) * p.pitch[axis],
            );
            putf(
                &mut report,
                8 + output * 4,
                (float(t, 0x50 + axis * 4) * p.scale[axis]) * p.pitch[axis],
            );
        }
        report[16..18].copy_from_slice(&t[0x158..0x15a]);
        report[18..20].copy_from_slice(&t[0x8a..0x8c]);
        report[20] = u8::from(status == 4 || (status == 5 && t[0x148] == 0));
        let keep = split(t, &mut report, p, geometries[index])?;
        report[21] = u8::from(forced);
        reports.data[start..start + 24].copy_from_slice(&report);
        t.copy_within(8..16, 16);
        if keep {
            let previous = u32at(t, 0x1d0);
            let gap = (sequence as u32).wrapping_sub(previous);
            if previous != 0 && gap > 1 {
                let bucket = if gap < 6 {
                    0
                } else if gap < 11 {
                    1
                } else if gap < 51 {
                    2
                } else if gap <= 100 {
                    3
                } else {
                    4
                };
                reports.gaps[bucket] = reports.gaps[bucket].wrapping_add(1);
            }
            put32(t, 0x1d0, sequence as u32);
            reports.data[0] += 1;
            if report[20] == 0 {
                let count = u32at(t, 0x14c).wrapping_add(1);
                put32(t, 0x14c, count);
            }
        }
        if reports.data[0] as usize >= p.maximum {
            break;
        }
    }
    Ok(())
}
pub fn handoff(store: &Store, source: u8) -> Option<u8> {
    let &index = store.order.first()?;
    if source != 1 {
        return None;
    }
    let t = &store.records[index];
    let status = store.status(index);
    if matches!(status, 2 | 3) {
        if t[0x154] == 0 {
            Some(0)
        } else {
            None
        }
    } else if status == 1 && (t[0x10d] == 2 || t[0x1d4] != 0) && t[0x155] != 0 {
        Some(t[0x1d4] & 1)
    } else {
        None
    }
}
pub fn process(
    store: &mut Store,
    reports: &mut Reports,
    p: &Profile,
    sequence: u16,
    previous_source: u8,
    current_source: u8,
    forward_source: u8,
) -> Result<Option<u8>, &'static str> {
    for index in store.order.clone() {
        if fix(
            store,
            index,
            p.bounds[index],
            p.margin,
            p.movement_threshold,
            forward_source,
            previous_source,
            p.virtual_regions[index],
        )?
        .0
        {
            store.active = store.active.wrapping_sub(1);
        }
    }
    assemble(
        store,
        reports,
        &p.reports,
        &p.geometries,
        sequence,
        previous_source,
    )?;
    Ok(handoff(store, current_source))
}
