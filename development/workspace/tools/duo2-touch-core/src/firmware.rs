//! Retained firmware-only reports and seeding of heat-based tracking.
use crate::{
    detection::{float, put16, put32, putf, u16at},
    detector::Detector,
    packet::Blob,
    tracker_store::Report,
    transition::inside,
};
#[derive(Default)]
pub struct Firmware {
    pub position: [f32; 2],
    pub history_flags: [u8; 2],
}
impl Firmware {
    pub fn decode(
        &mut self,
        blobs: &[Blob],
        buffer: &mut [u8; 2500],
        width: usize,
        height: usize,
    ) -> Result<Vec<Report>, &'static str> {
        if blobs.len() > 20 {
            return Err("Firmware contact capacity");
        }
        let mut reports = Vec::new();
        for (index, b) in blobs.iter().enumerate() {
            if matches!(b.classification, 9 | 10) {
                continue;
            }
            let start = 4 + reports.len() * 52;
            let mut r: Report = buffer[start..start + 52].try_into().unwrap();
            let [x, y] = b.xy_bits.map(f32::from_bits);
            if !x.is_finite() || !y.is_finite() {
                return Err("Nonfinite firmware coordinate");
            }
            putf(&mut r, 0, x);
            putf(&mut r, 4, y);
            for (i, v) in b.bounds.iter().enumerate() {
                put16(&mut r, 0x18 + i * 2, *v as u16);
            }
            put16(&mut r, 0x20, b.age);
            put16(&mut r, 0x22, b.age);
            for (o, v) in [
                (0x26, b.classification),
                (0x27, b.flags),
                (0x28, b.flags),
                (0x29, b.noise),
                (0x2a, b.area),
                (0x2e, b.border_flags),
                (0x2f, index as u8),
                (0x30, 1),
                (0x31, 1),
            ] {
                r[o] = v;
            }
            put16(&mut r, 0x2c, 0x100);
            r[0x32] =
                u8::from(x <= 1. || y <= 1. || width as f32 - 2. <= x || height as f32 - 2. <= y);
            let [l, t, rr, bb] = b.bounds.map(i32::from);
            let span = ((bb - t).max(rr - l) + 1) as u8;
            putf(
                &mut r,
                0x10,
                if span < 3 { 3. } else { f32::from(span) * 2. },
            );
            self.position = [x, y];
            let edges = u8::from(l == 0 || rr == width as i32 - 1)
                + u8::from(t == 0 || bb == height as i32 - 1);
            self.history_flags = [u8::from(edges != 0), u8::from(edges > 1)];
            buffer[start..start + 52].copy_from_slice(&r);
            reports.push(r);
        }
        buffer[0] = reports.len() as u8;
        Ok(reports)
    }
}
impl Detector {
    pub fn transition(
        &mut self,
        r: &Report,
        sequence: u16,
        source: u8,
        shared: u8,
        history: [u8; 2],
    ) -> Result<bool, &'static str> {
        if shared > 1 {
            return Err("Invalid shared classification");
        }
        if self.store.active != 0 || self.store.allocated != 0 {
            for i in 0..48 {
                self.store.set_status(i, 0);
            }
        }
        let position = [float(r, 8), float(r, 12)];
        if self.palm.active == 1 || inside(position, self.profile.virtual_region) {
            return Ok(false);
        }
        let t = &mut self.store.records[0];
        let area = u16at(r, 0x22);
        for (base, values) in [
            (
                0,
                vec![position[0], position[1], 0., -9999., -9999., -9999.],
            ),
            (0x1c, vec![0., 0.]),
            (0x50, vec![1., 1.]),
            (
                0x60,
                vec![position[0], position[1], 0., -9999., -9999., -9999.],
            ),
            (
                0x240,
                vec![position[0], position[1], position[0], position[1]],
            ),
        ] {
            for (i, v) in values.into_iter().enumerate() {
                putf(t, base + i * 4, v);
            }
        }
        t[0x18..0x1c].copy_from_slice(&r[0x10..0x14]);
        t[0x24..0x2c].copy_from_slice(&r[0x18..0x20]);
        for (o, v) in [
            (0x2c, 1),
            (0x2e, area),
            (0x30, 0),
            (0x34, 1),
            (0x7c, area),
            (0x250, u16::from(shared == 0)),
            (0x252, 0),
            (0x254, area),
        ] {
            put16(t, o, v);
        }
        t[0x36..0x39].copy_from_slice(&[180, 0, r[0x2a]]);
        put32(t, 0x3c, 1);
        t[0x40..0x47].copy_from_slice(&[0, 0, 1, r[0x32], 0, 0, 0]);
        t[0x58] = shared;
        put32(t, 0x5c, 0);
        put32(t, 0x78, (shared as u32) << 2);
        t[0x80..0x90].fill(0);
        t[0x256..0x258].copy_from_slice(&history);
        t[0x259] = 0;
        t[0x25a] = u8::from(source != 0);
        self.store.active = 1;
        self.store.allocated = 1;
        self.previous_sequence = sequence;
        Ok(true)
    }
}
