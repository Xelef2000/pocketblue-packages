//! Pen-driven palm rejection with explicit live pen context.
use crate::detection::{float, u16at, u32at, Store};
pub struct Profile {
    pub radial_enabled: bool,
    pub border_enabled: bool,
    pub flips: [bool; 2],
    pub dimensions: [usize; 2],
    pub bounds: [f32; 4],
    pub angle_mode: u8,
    pub sector_offsets: [i32; 6],
    pub margin: u8,
}
#[derive(Default)]
pub struct State {
    pub total: u32,
    pub count: u32,
    pub learned: i16,
    pub active: u8,
}
#[derive(Default)]
pub struct Frame {
    pub present: u8,
    pub position: [f32; 2],
    pub orientation: i32,
    pub side: u8,
    pub angle: u16,
    pub valid: u8,
    pub category: u32,
    pub radial_count: u32,
    pub border_count: u32,
    pub processed_count: u32,
    pub histogram: [u32; 16],
}
fn angle(position: [f32; 2], pen: [f32; 2], mut flips: [bool; 2], special: u8) -> i32 {
    let [x, y] = position;
    let [px, py] = pen;
    let dy = y - py;
    let dx = x - px;
    let ratio = dy / dx;
    let angle = (((ratio as f64).atan() as f32) * 57.29578f32) as i32;
    let right = x > px;
    let below = y > py;
    if special != 0 && flips[0] && flips[1] {
        flips[0] = false;
    }
    match flips {
        [false, false] => {
            if right {
                if below {
                    360 - angle
                } else {
                    -angle
                }
            } else {
                180 - angle
            }
        }
        [false, true] => {
            if right {
                if below {
                    angle
                } else {
                    360 + angle
                }
            } else {
                180 + angle
            }
        }
        [true, false] => {
            if right {
                180 + angle
            } else if below {
                360 + angle
            } else {
                angle
            }
        }
        [true, true] => {
            if right {
                180 - angle
            } else if below {
                -angle
            } else {
                360 - angle
            }
        }
    }
}
fn sector(f: &Frame, p: &Profile) -> (i16, i16) {
    let [left_side, right_side, left_other, right_other, fallback_start, fallback_end] =
        p.sector_offsets;
    let (mut low, mut high);
    if f.angle != 65535 && f.valid != 0 {
        low = (i32::from(f.angle / 100) - if f.side != 0 { left_side } else { left_other }) as i16;
        if low < 0 {
            low = low.wrapping_add(360);
        }
        high =
            (i32::from(f.angle / 100) + if f.side != 0 { right_side } else { right_other }) as i16;
    } else {
        let heading = if f.side != 0 {
            f.orientation
        } else if f.orientation + 90 == 360 {
            0
        } else {
            f.orientation + 90
        };
        low = (heading + fallback_start) as i16;
        if low >= 360 {
            low = low.wrapping_sub(360);
        }
        high = (heading + fallback_end) as i16;
    }
    if high >= 360 {
        high = high.wrapping_sub(360);
    }
    (low, high)
}
fn contains(mut low: i16, mut high: i16, angle: i32, learned: i16, adjust: u8) -> bool {
    if adjust == 1
        && learned != 0
        && (if learned < 0 {
            i32::from(learned) + i32::from(low)
        } else {
            i32::from(learned) - i32::from(high)
        })
        .abs()
            > 10
    {
        low = low.wrapping_sub(learned) % 360;
        high = high.wrapping_sub(learned) % 360;
    }
    let angle = angle as i16;
    let width = high
        .wrapping_sub(low)
        .wrapping_add(if low > high { 360 } else { 0 });
    let relative = angle
        .wrapping_sub(low)
        .wrapping_add(if low > angle { 360 } else { 0 });
    relative <= width
}
fn border(mut position: [f32; 2], p: &Profile, f: &Frame) -> bool {
    for (i, v) in position.iter_mut().enumerate() {
        if p.flips[i] {
            *v = (p.dimensions[i] - 1) as f32 - *v;
        }
    }
    let [x, y] = position;
    let [xmin, xmax, ymin, ymax] = p.bounds;
    let mut index = if f.side != 0 { 16 } else { 0 }
        + match f.orientation {
            90 => 4,
            180 => 8,
            270 => 12,
            _ => 0,
        };
    if x > xmax {
        index |= 1;
    } else if x < xmin {
    } else if y > ymax {
        index |= 3;
    } else if y < ymin {
        index |= 2;
    } else {
        return false;
    }
    (0xa56a56a9u32 >> index) & 1 != 0
}
pub fn reject(store: &mut Store, p: &Profile, s: &mut State, f: &mut Frame) {
    if f.present == 0 {
        s.total = 0;
        s.count = 0;
        s.active = 0;
        return;
    }
    let (mut selected, mut maximum) = (0, 0u16);
    let ready = f.angle != 65535 && f.valid != 0;
    for index in 0..48 {
        if store.status(index) == 0 {
            continue;
        }
        let t = store.records[index];
        let area = u16at(&t, 0x2e);
        if i32::from(area) > i32::from(maximum as i16) {
            maximum = area;
            selected = index;
        }
        let slot = 0x78 + t[0x259] as usize * 0x30;
        if u32at(&t, slot) == 1 {
            continue;
        }
        let position = [float(&t, 0), float(&t, 4)];
        if p.radial_enabled && (s.active != 0 || ready) {
            if s.active == 0 {
                s.active = 1;
            }
            let (low, high) = sector(f, p);
            let a = angle(position, f.position, p.flips, p.angle_mode);
            if contains(low, high, a, s.learned, p.margin) {
                store.set_kind(index, 1);
                f.radial_count = f.radial_count.wrapping_add(1);
            }
        }
        if u32at(&store.records[index], slot) != 1 && p.border_enabled && border(position, p, f) {
            store.set_kind(index, 1);
            f.border_count = f.border_count.wrapping_add(1);
        }
        f.processed_count = f.processed_count.wrapping_add(1);
    }
    let t = &store.records[selected];
    let a = angle(
        [float(t, 0), float(t, 4)],
        f.position,
        p.flips,
        p.angle_mode,
    );
    if u16at(t, 0x2e) > 15 {
        s.total = s
            .total
            .wrapping_add(u32::from(f.angle / 100))
            .wrapping_sub(a as i16 as i32 as u32);
        s.count = s.count.wrapping_add(1);
        if s.count == 700 {
            s.learned = ((s.total as i32) / 700) as i16;
            s.total = 0;
            s.count = 0;
        }
    }
    if f.angle == 65535 || f.valid == 0 || f.category < 75 || f.category == 400 {
        return;
    }
    let mut delta = (i32::from(f.angle / 100) - a) as i16;
    if delta < 0 {
        delta = delta.wrapping_add(360);
    }
    let quadrant = (delta as f32 / 90.) as i32;
    if !(0..4).contains(&quadrant) {
        return;
    }
    let band = if f.category < 141 {
        0
    } else if f.category < 236 {
        1
    } else if f.category < 346 {
        2
    } else if f.category <= 360 {
        3
    } else {
        return;
    };
    let index = band * 4 + quadrant as usize;
    f.histogram[index] = f.histogram[index].wrapping_add(1);
}
