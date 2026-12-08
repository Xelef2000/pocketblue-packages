//! Owned downstream tracker slots and coordinate history; no native pointers.
use crate::detection::{float, put16, put32, putf, u16at, u32at};
use crate::palm::sequence_gap;
use std::collections::VecDeque;
pub const SIZE: usize = 0x1f0;
pub type Record = [u8; SIZE];
pub type Report = [u8; 52];
pub struct Store {
    pub records: Box<[Record; 20]>,
    pub histories: [VecDeque<[u8; 8]>; 20],
    pub order: Vec<usize>,
    pub active: u8,
    pub opened: u8,
    pub identifier: u16,
}
impl Default for Store {
    fn default() -> Self {
        Self {
            records: Box::new([[0; SIZE]; 20]),
            histories: std::array::from_fn(|_| VecDeque::new()),
            order: Vec::new(),
            active: 0,
            opened: 0,
            identifier: 0,
        }
    }
}
#[derive(Clone)]
pub struct Initialization {
    pub radius: i32,
    pub small_limits: [u16; 2],
}
#[derive(Clone)]
pub struct Admission {
    pub initialization: Initialization,
    pub source: u8,
    pub kind: u8,
    pub config_byte: u8,
    pub irregular: u8,
    pub margin: f32,
    pub bounds: [f32; 2],
    pub blocked: [u8; 2],
}
impl Store {
    pub fn status(&self, index: usize) -> u32 {
        u32at(&self.records[index], 0xd4)
    }
    pub fn set_status(&mut self, index: usize, status: u32, previous_source: u8) {
        let t = &mut self.records[index];
        if status == 2 && t[0x10d] == 2 {
            return;
        }
        put32(t, 0xd4, status);
        t[0xdb] = if status == 3 {
            t[0xdb].wrapping_add(1)
        } else {
            0
        };
        if status == 5 && previous_source == 1 && u32at(t, 0x14c) == 0 {
            let statistics = u32at(t, 0x1cc).wrapping_add(1);
            put32(t, 0x1cc, statistics);
        }
    }
    pub fn initialize(
        &mut self,
        index: usize,
        r: &Report,
        p: &Admission,
        mode: u8,
        identifier: u16,
    ) {
        let t = &mut self.records[index];
        for (offset, length) in [
            (0xdb, 1),
            (0x164, 4),
            (0x15a, 1),
            (0x15c, 8),
            (0xd0, 1),
            (0x58, 8),
            (0xd8, 2),
            (0x150, 4),
            (0x14c, 4),
            (0x78, 16),
            (0x70, 8),
            (0xf2, 2),
            (0x48, 8),
            (0x144, 4),
            (0xda, 1),
            (0x148, 1),
            (0x60, 16),
            (0xe4, 8),
            (0xe9, 8),
            (0xf4, 4),
            (0x104, 1),
            (0x10b, 1),
            (0x1d0, 4),
            (0x10d, 1),
        ] {
            t[offset..offset + length].fill(0);
        }
        t[0x155] = u8::from(mode == 0);
        put32(t, 0xd4, 1);
        put16(t, 0x158, identifier);
        for offset in [0, 0x38, 0x20, 0x18, 0x168] {
            t[offset..offset + 8].copy_from_slice(&r[..8]);
        }
        t[0x40..0x48].copy_from_slice(&r[8..16]);
        t[0x154] = 1;
        t[0x8a..0x8c].copy_from_slice(&r[0x24..0x26]);
        putf(t, 0xf8, p.initialization.radius as f32);
        t[0x107..0x109].copy_from_slice(&[1, 1]);
        t[0x110..0x140].fill(0);
        self.histories[index].clear();
        t[0x141] = u8::from(p.irregular != 0);
        putf(
            t,
            0x50,
            (i32::from(u16at(r, 0x1c)) - i32::from(u16at(r, 0x18)) + 1) as f32,
        );
        putf(
            t,
            0x54,
            (i32::from(u16at(r, 0x1e)) - i32::from(u16at(r, 0x1a)) + 1) as f32,
        );
        t[0x143] = r[0x2a];
        let small = u16at(r, 0x22) <= p.initialization.small_limits[usize::from(p.source != 0)];
        let measure = 1. - ((u32at(r, 0x14) as f32) * 0.0022203543f32 + 0.6f32);
        // The reference compares the binary32 measure to a double literal .12.
        t[0x142] = u8::from(p.source != 0 || f64::from(measure) < 0.12 || small);
        t[0x10a] = u8::from(small);
        let area = u16at(r, 0x20);
        put16(t, 0xfc, area);
        putf(t, 0x100, area as f32);
        t[0x10c] = 0;
        t[0x190..0x198].fill(0);
        t[0x157] = u8::from(p.kind == 5);
        t[0x1c1] = p.config_byte;
        t[0x156] = r[0x30];
        t[0x1d4] = u8::from(r[0x32] != 0);
        t[0x1d8..0x1e0].copy_from_slice(&r[..8]);
        t[0x1e0..0x1e8].copy_from_slice(&r[..8]);
    }
    pub fn open(&mut self, r: &Report, p: &Admission) -> (Report, Option<usize>, &'static str) {
        let mut incoming = *r;
        incoming[0x2c] = 1;
        if self.active >= 20 {
            return (incoming, None, "capacity");
        }
        let mut reason = "enabled";
        if incoming[0x29] == 0 {
            if p.margin <= 0. {
                return (incoming, None, "disabled");
            }
            let x = float(&incoming, 0);
            let y = float(&incoming, 4);
            reason = if x < p.margin {
                "left"
            } else if p.bounds[0] - x < p.margin {
                "right"
            } else if y < p.margin && p.blocked[0] == 0 {
                "top"
            } else if p.bounds[1] - y < p.margin && p.blocked[1] == 0 {
                "bottom"
            } else {
                return (incoming, None, "interior");
            };
        }
        let Some(index) = (0..20).find(|i| self.status(*i) == 0) else {
            return (incoming, None, "no-slot");
        };
        self.initialize(index, &incoming, p, 0, self.identifier);
        self.opened = self.opened.wrapping_add(1);
        self.active = self.active.wrapping_add(1);
        self.identifier = self.identifier.wrapping_add(1);
        if self.identifier == 65534 {
            self.identifier = 0;
        }
        self.order.push(index);
        (incoming, Some(index), reason)
    }
    pub fn retire(&mut self, previous_source: u8) {
        let order = self.order.clone();
        self.order.clear();
        for i in order {
            let status = self.status(i);
            if status == 4 || (status == 5 && self.records[i][0x148] == 0) {
                self.set_status(i, 0, previous_source);
            } else {
                self.order.push(i);
            }
        }
    }
    pub fn force_close(&mut self, previous_source: u8) {
        for i in self.order.clone() {
            if !matches!(self.status(i), 4 | 5) {
                self.set_status(i, 5, previous_source);
                self.active = self.active.wrapping_sub(1);
            }
        }
    }
    pub fn clean(&mut self, previous_source: u8) {
        for i in self.order.clone() {
            self.set_status(i, 0, previous_source);
        }
        self.order.clear();
        self.active = 0;
    }
}
#[derive(Default)]
pub struct Events {
    pub previous_sequence: u16,
    pub previous_timing_sequence: u16,
    pub consecutive: u8,
    pub carried: u8,
}
impl Events {
    pub fn retire(&mut self, store: &mut Store, sequence: u16, previous_source: u8) -> bool {
        store.retire(previous_source);
        let forced = sequence_gap(self.previous_sequence, sequence) >= 10;
        if forced {
            store.force_close(previous_source);
        }
        self.previous_sequence = sequence;
        forced
    }
    pub fn timing(&mut self, general: &mut [u8; 192], mut event: u8) -> u8 {
        let sequence = u16at(general, 4);
        let previous = u32at(general, 8);
        let mut interval = u32at(general, 16);
        if general[13] == 1 && previous != 0 {
            interval = interval.wrapping_add(previous);
            event = 1;
        }
        if (sequence as u32).wrapping_sub(self.previous_timing_sequence as u32) == 2 {
            interval = interval.wrapping_add(10000);
            general[12] = 0x34;
            event = 1;
        }
        put32(general, 8, interval);
        self.previous_timing_sequence = sequence;
        event
    }
    pub fn history(
        &mut self,
        event: u8,
        enabled: u8,
        firmware_count: usize,
        detector_count: usize,
    ) {
        if event == 1 && (enabled == 0 || firmware_count == 0) && detector_count == 0 {
            self.consecutive = self.consecutive.wrapping_add(1);
            self.carried = self.consecutive;
        } else {
            self.carried = self.consecutive;
            self.consecutive = 0;
        }
    }
}
#[derive(Default)]
pub struct FrameState {
    pub previous_flag: u8,
    pub current_flag: u8,
    pub blocked: [u8; 2],
    pub delta: f32,
    pub high_noise: u8,
    pub enough_velocity: u8,
}
pub struct Preparation {
    pub delta: f32,
    pub noise: u8,
    pub blocked: [u8; 2],
    pub irregular: u8,
    pub carried: usize,
    pub flag: u8,
}
impl FrameState {
    pub fn prepare(
        &mut self,
        store: &mut Store,
        frame: &Preparation,
        velocity_threshold: f32,
    ) -> u8 {
        store.opened = 0;
        self.delta = frame.delta;
        self.blocked = frame.blocked;
        let keep = self.current_flag == 1 && (frame.irregular == 1 || frame.carried == 1);
        self.current_flag = if keep { 1 } else { self.previous_flag };
        self.previous_flag = frame.flag;
        for &index in &store.order {
            let t = &mut store.records[index];
            t[0x108] = 0;
            t[0x106] = t[0x105];
            t[0x105] = 255;
            let status = u32at(t, 0xd4);
            if matches!(status, 2 | 3) && frame.irregular == 0 {
                for axis in 0..2 {
                    let pos = float(t, (if status == 2 { 0x18 } else { 0x20 }) + axis * 4);
                    let v = float(t, 0x58 + axis * 4);
                    putf(t, 0x20 + axis * 4, pos + v * frame.delta);
                }
            }
        }
        self.enough_velocity =
            u8::from(store.active == 1 && float(&store.records[0], 0x70) >= velocity_threshold);
        self.high_noise = u8::from(self.enough_velocity != 0 && frame.noise == 1);
        frame.noise
    }
}
