//! Unmatched contact history retention. Palm lookup is supplied by the pipeline.
use crate::detection::{float, u16at, u32at, Record, Store};
use crate::transition::inside;
pub struct Profile {
    pub single_mode: u8,
    pub modes: [[u8; 20]; 2],
    pub posture_base: u8,
}
#[derive(Default)]
pub struct Context {
    pub palm_gate: u8,
}
pub struct Frame {
    pub posture: u8,
    pub frame_flag: u8,
    pub detection_count: usize,
    pub virtual_region: Option<[f32; 5]>,
}
fn signed16(b: &[u8], o: usize) -> i16 {
    u16at(b, o) as i16
}
#[allow(clippy::too_many_arguments)]
pub fn evaluate(
    t: &Record,
    cfg: &[u8; 20],
    mode: usize,
    posture: u8,
    posture_base: u8,
    frame: u8,
    strength: f32,
    virtual_inside: bool,
) -> Result<(bool, usize, &'static str), &'static str> {
    let age = u16at(t, 0x2c);
    if age == 0 || t[0x259] >= 10 {
        return Err("Invalid tap history");
    }
    let count = age.min(10) as usize;
    let result = |reason| Ok((reason == "accepted", count, reason));
    let maximum = cfg[12].max(posture_base.wrapping_add(if posture == 1 { 5 } else { 0 }));
    if age < (cfg[if frame != 0 { 11 } else { 10 }] as u16) || age > maximum as u16 {
        return result("age");
    }
    if u16at(t, 0x34) > 2 {
        return result("streak");
    }
    let ring = t[0x259] as usize;
    let kind = u32at(t, 0x78 + ring * 0x30);
    if kind != 4
        && (mode != 0 || kind != 1)
        && (!matches!(kind, 0 | 2) || u32at(t, 0x78 + ((ring + 9) % 10) * 0x30) != 4)
    {
        return result("kind");
    }
    let area = u16at(t, 0x254);
    if area > u16at(cfg, 8) {
        return result("large");
    }
    if (area < u16at(cfg, if posture == 1 { 6 } else { 4 }) || t[0x44] == 1)
        && (!virtual_inside || strength < 0.15)
    {
        return result("virtual");
    }
    if float(t, 0x54) > 4. {
        return result("peak");
    }
    if strength < [0.095, 0.11][mode] {
        return result("strength");
    }
    let (mut extra_x, mut extra_y) = if t[0x43] == 1 {
        (cfg[16] as i8 as i32, cfg[17] as i8 as i32)
    } else {
        (0, 0)
    };
    if float(t, 0x50) / age as f32 > 2.4 {
        extra_x += 3;
        extra_y += 3;
    }
    let (mut low_x, mut low_y, mut high_x, mut high_y) = (f32::MAX, f32::MAX, 0f32, 0f32);
    let (mut sx, mut sy, mut sz) = (0f32, 0f32, 0f32);
    for i in 0..count {
        let off = 0x60 + ((ring + 10 - i) % 10) * 0x30;
        let x = float(t, off);
        let y = float(t, off + 4);
        // Python min/max retain the existing value when the comparison is unordered.
        if x < low_x {
            low_x = x;
        }
        if x > high_x {
            high_x = x;
        }
        if y < low_y {
            low_y = y;
        }
        if y > high_y {
            high_y = y;
        }
        let kind = u32at(t, off + 24);
        if i != 0 && kind != 4 && (mode != 0 || kind != 1) {
            return result("history-kind");
        }
        sx += float(t, off + 8);
        sy += float(t, off + 12);
        sz += float(t, off + 16);
    }
    if high_y - low_y > cfg[18] as f32 || high_x - low_x > cfg[18] as f32 {
        return result("motion");
    }
    let reciprocal = 1. / count as f32;
    let (x, y, z) = (reciprocal * sx, reciprocal * sy, reciprocal * sz);
    let tx = (extra_x + signed16(cfg, 2) as i32) as f32;
    let tz = (extra_y + signed16(cfg, 0) as i32) as f32;
    if x < tx && z < tz {
        return result("low-signal");
    }
    if y > cfg[13] as i8 as f32 {
        return result("background");
    }
    let dx = x - y;
    let dz = z - y;
    let passed = if x >= tx && z < tz {
        dx >= cfg[15] as i8 as f32
    } else if z >= tz && x < tx {
        dz >= cfg[14] as i8 as f32
    } else {
        dx >= cfg[15] as i8 as f32 || dz >= cfg[14] as i8 as f32
    };
    result(if passed { "accepted" } else { "contrast" })
}
pub type Decision = (usize, &'static str, Option<&'static str>);
pub fn unmatched(
    store: &mut Store,
    p: &Profile,
    c: &mut Context,
    f: &Frame,
    signals: &[f32; 256],
    lookup: impl Fn(&Record, u8) -> bool,
) -> Result<Vec<Decision>, &'static str> {
    let mut decisions = Vec::new();
    for index in 0..48 {
        let t = store.records[index];
        let status = store.status(index);
        if status == 0 || t[0x47] != 0 {
            continue;
        }
        if status == 1 {
            let mode = usize::from(
                !(p.single_mode != 0
                    && store.active <= 1
                    && t[0x42] != 0
                    && f.detection_count == 0),
            );
            let selected = &p.modes[mode];
            c.palm_gate = 0;
            let (accepted, count, reason) = evaluate(
                &t,
                selected,
                mode,
                f.posture,
                p.posture_base,
                f.frame_flag,
                signals[t[0x36] as usize],
                inside([float(&t, 0), float(&t, 4)], f.virtual_region),
            )?;
            if accepted && (mode == 0 || !lookup(&t, c.palm_gate)) {
                store.set_status(index, 4);
                store.set_kind(index, 0);
                c.palm_gate = mode as u8 ^ 1;
                store.records[index][0x41] = count.min(selected[19] as usize) as u8;
            }
            if store.status(index) != 4 {
                store.set_status(index, 3);
            }
            decisions.push((index, "analyze", Some(reason)));
        } else if matches!(status, 2 | 4) && t[0x41] == 0 {
            store.set_status(index, 3);
            decisions.push((index, "close", None));
        }
    }
    Ok(decisions)
}
