//! Jitter suppression and bounded backward-history reconstruction.
use crate::detection::{float, put16, put32, putf, u16at, u32at};
use crate::tracker_store::Store;
#[derive(Clone)]
pub struct Jitter {
    pub tables: [[[f32; 6]; 2]; 2],
    pub region_flags: [u8; 2],
    pub axis: usize,
    pub length: f32,
    pub minimum: f32,
    pub settling_limit: u8,
    pub enabled: u8,
}
pub fn jitter(
    store: &mut Store,
    index: usize,
    p: &Jitter,
    source: u8,
) -> Result<(usize, usize), &'static str> {
    let t = &mut store.records[index];
    let topology = u32at(t, 0x198);
    if topology > 2 || p.axis > 1 {
        return Err("Invalid jitter geometry");
    }
    let region = if topology == 2 {
        usize::from(float(t, 0x38 + p.axis * 4) > p.length * 0.5)
    } else {
        topology as usize
    };
    let alternate = usize::from(p.region_flags[region] != 0);
    let thresholds = p.tables[alternate][usize::from(source != 0)];
    let x = float(t, 0x160);
    let y = float(t, 0x164);
    let dx = x - float(t, 0);
    let dy = y - float(t, 4);
    let ax = dx.abs();
    let ay = dy.abs();
    let mut status = u32at(t, 0xe4);
    let directions = |t: &mut [u8], a: f32, b: f32| {
        let tx = p.minimum.max(thresholds[4] * 0.5);
        let ty = p.minimum.max(thresholds[5] * 0.5);
        t[0xed] = u8::from(a.abs() > tx && a > 0.);
        t[0xef] = u8::from(a.abs() > tx && a <= 0.);
        t[0xee] = u8::from(b.abs() > ty && b > 0.);
        t[0xf0] = u8::from(b.abs() > ty && b <= 0.);
    };
    if status == 1 {
        if ax <= thresholds[2] && ay <= thresholds[3] {
            put16(t, 0xf2, 0);
            return Ok((region, alternate));
        }
        status = 2;
        directions(t, dx, dy);
        putf(t, 0, x);
        putf(t, 4, y);
    } else if status == 0 {
        let age = u32at(t, 0xe8).wrapping_add(1);
        put32(t, 0xe8, age);
        if ax > thresholds[0] || ay > thresholds[1] {
            status = 2;
            directions(t, dx, dy);
            putf(t, 0, x);
            putf(t, 4, y);
        }
        if age > 8 {
            put32(t, 0xe4, 1);
            put16(t, 0xf2, 0);
            return Ok((region, alternate));
        }
    } else if ax > thresholds[4] || ay > thresholds[5] {
        if status == 3 {
            status = 2;
        }
        directions(t, dx, dy);
        putf(t, 0, x);
        putf(t, 4, y);
    } else {
        if status == 2 {
            let anchor = [float(t, 0), float(t, 4)];
            putf(t, 0xdc, anchor[0]);
            putf(t, 0xe0, anchor[1]);
            status = 3;
            t[0xec] = 1;
        } else {
            let adx = x - float(t, 0xdc);
            let ady = y - float(t, 0xe0);
            if adx.abs() > thresholds[4] || ady.abs() > thresholds[5] {
                t[0xec] = 0;
                status = 2;
                directions(t, adx, ady);
            } else {
                t[0xec] = t[0xec].wrapping_add(1);
                if t[0xec] == p.settling_limit {
                    status = 1;
                }
            }
        }
        if t[if dx > 0. { 0xef } else { 0xed }] == 0 {
            putf(t, 0, x);
        }
        if t[if dy > 0. { 0xf0 } else { 0xee }] == 0 {
            putf(t, 4, y);
        }
    }
    let moving = if status == 2 {
        u16at(t, 0xf2).wrapping_add(1)
    } else {
        0
    };
    put16(t, 0xf2, moving);
    put32(t, 0xe4, status);
    Ok((region, alternate))
}
#[derive(Clone)]
pub struct History {
    pub bounds: [f32; 2],
    pub border_bases: [f32; 3],
    pub border_step: f32,
    pub direction_limits: [f32; 2],
    pub line_thresholds: [f32; 2],
}
fn bytes(position: [f32; 2]) -> [u8; 8] {
    let mut out = [0; 8];
    out[..4].copy_from_slice(&position[0].to_le_bytes());
    out[4..].copy_from_slice(&position[1].to_le_bytes());
    out
}
fn line_border(
    border: u8,
    first: [f32; 2],
    second: [f32; 2],
    thresholds: [f32; 2],
    bounds: [f32; 2],
) -> [f32; 2] {
    let dx = second[0] - first[0];
    let dy = second[1] - first[1];
    let mut slope = 0f32;
    let mut intercept = second[1];
    let vertical = dx.abs() <= thresholds[0];
    if !vertical && dy.abs() > thresholds[1] {
        slope = dy / dx;
        intercept = second[1] - slope * second[0];
    }
    if matches!(border, 1 | 4) {
        let x = if border == 1 { 0. } else { bounds[0] };
        if vertical {
            return [x, intercept];
        }
        let mut y = slope * x + intercept;
        if 0. <= y && y <= bounds[1] {
            return [x, y];
        }
        y = y.max(0.).min(bounds[1]);
        [(y - intercept) / slope, y]
    } else {
        let y = if border == 2 { 0. } else { bounds[1] };
        if vertical || slope == 0. {
            return [second[0], y];
        }
        let mut x = (y - intercept) / slope;
        if 0. <= x && x <= bounds[0] {
            return [x, y];
        }
        x = x.max(0.).min(bounds[0]);
        [x, intercept + slope * x]
    }
}
pub fn history(
    store: &mut Store,
    index: usize,
    p: &History,
    source: u8,
    frame_flag: u8,
    irregular: u8,
) -> Result<&'static str, &'static str> {
    let t = &mut store.records[index];
    let current = [float(t, 0x38), float(t, 0x3c)];
    let previous = [float(t, 0x28), float(t, 0x2c)];
    let older = [float(t, 0x30), float(t, 0x34)];
    let history = &mut store.histories[index];
    if t[0x10d] == 0 {
        if source == 0
            && (current[0] == 0.
                || current[0] == p.bounds[0]
                || current[1] == 0.
                || current[1] == p.bounds[1])
        {
            t[0x10d] = 3;
            return Ok("finished");
        }
        if frame_flag == 1
            || (0. < previous[0]
                && previous[0] < p.bounds[0]
                && 0. < previous[1]
                && previous[1] < p.bounds[1])
        {
            let mut threshold = p.border_bases[if t[0x157] == 1 {
                2
            } else if source == 1 || frame_flag == 1 {
                1
            } else {
                0
            }];
            if irregular >= 2 {
                threshold += p.border_step * irregular as f32;
            } else if t[0x141] == 1 {
                threshold += p.border_step;
            }
            let dx = current[0] - previous[0];
            let dy = current[1] - previous[1];
            if t[0x1c1] == 1 {
                threshold += if dx.abs() > dy.abs() {
                    dx.abs()
                } else {
                    dy.abs()
                };
            }
            let mask = u8::from(previous[0] <= threshold + dx)
                | (u8::from(previous[1] <= threshold + dy) << 1)
                | (u8::from(p.bounds[0] - previous[0] <= threshold - dx) << 2)
                | (u8::from(p.bounds[1] - previous[1] <= threshold - dy) << 3);
            t[0x10e] = mask;
            t[0x10d] = if mask != 0 { 2 } else { 3 };
            return Ok("threshold");
        }
        if history.len() >= 4096 {
            return Err("Backward history capacity");
        }
        history.push_back(t[0x28..0x30].try_into().unwrap());
        t[0x10d] = 1;
        t[0x10f] = 0;
        return Ok("seed");
    }
    let mut direction = 0;
    for (bit, axis, sign) in [(1, 0, 1f32), (4, 0, -1.), (2, 1, 1.), (8, 1, -1.)] {
        if t[0x10e] & bit == 0 {
            continue;
        }
        let first = sign * (current[axis] - previous[axis]);
        let second = sign * (previous[axis] - older[axis]);
        let span = sign * (current[axis] - older[axis]);
        if (first >= p.direction_limits[0] && second >= p.direction_limits[0])
            || (span >= p.direction_limits[1] && t[0x142] == 0)
        {
            direction = bit;
            break;
        }
    }
    if direction == 0 {
        t[0x10d] = 3;
        return Ok("direction");
    }
    if history.len() > 4091 {
        return Err("Backward history capacity");
    }
    t[0x10d] = 1;
    t[0x10f] = 1;
    let border = line_border(direction, older, previous, p.line_thresholds, p.bounds);
    history.push_back(bytes(border));
    let distance = |a: [f32; 2], b: [f32; 2]| {
        let dx = a[0] - b[0];
        let dy = a[1] - b[1];
        (dx * dx + dy * dy).sqrt()
    };
    let span = distance(older, border);
    let step = distance(previous, older);
    let whole = if step == 0. {
        if span == 0. {
            0
        } else {
            i32::MAX
        }
    } else {
        (span / step) as i32
    };
    let count = if whole > 3 { 2 } else { whole - 1 };
    let mut accumulated = border;
    for _ in 0..count.max(0) {
        for i in 0..2 {
            accumulated[i] += (older[i] - border[i]) / (count + 1) as f32;
        }
        history.push_back(bytes(accumulated));
    }
    history.push_back(t[0x30..0x38].try_into().unwrap());
    history.push_back(t[0x28..0x30].try_into().unwrap());
    Ok("direction")
}
