//! Postprocessing dispatch and retained timing/identity state.
//! Stage implementations own their typed histories and the shared report arena.
use crate::snapshot::*;
pub struct Buffers {
    pub data: [u8; 0x1708],
    pub output: [u8; 0x1d0],
    pub source: [u8; 0x180],
    pub current: [u8; 0xc8],
    pub category: u32,
    pub head: u64,
}
pub trait Stages {
    fn digital(&mut self, b: &mut Buffers) -> Result<(), String>;
    fn zero(&mut self, b: &mut Buffers) -> Result<(), String>;
    /// Returns the track status, after updating category, head and current.
    fn track(&mut self, b: &mut Buffers) -> Result<u32, String>;
    fn speed(&mut self, b: &mut Buffers, input: &[u8; 0xc0]) -> Result<(), String>;
    fn reports(&mut self, b: &mut Buffers) -> Result<(), String>;
    fn reset(&mut self, b: &mut Buffers) -> Result<(), String>;
}
pub fn reset_scalars(data: &mut [u8; 0x1708]) {
    for (offset, count) in [
        (0x167d, 1),
        (0x16b8, 1),
        (0x16d2, 2),
        (0x1700, 1),
        (0x16cc, 4),
        (0x1658, 16),
        (0x1680, 21),
        (0x16c6, 4),
        (0x16eb, 21),
    ] {
        data[offset..offset + count].fill(0);
    }
    data[0x16d0] = 255;
}
fn reset(b: &mut Buffers, stages: &mut impl Stages) -> Result<(), String> {
    reset_scalars(&mut b.data);
    stages.reset(b)
}
pub fn speed_input(b: &Buffers) -> [u8; 0xc0] {
    let mut input = [0; 0xc0];
    for (dst, src, count) in [
        (0, 0x18, 4),
        (4, 0xb0, 1),
        (8, 0xb4, 4),
        (12, 0xa0, 4),
        (16, 0xc4, 8),
        (24, 0xd8, 4),
        (28, 0x74, 2),
        (44, 0x134, 1),
        (48, 0x138, 4),
        (52, 0x178, 1),
        (56, 0xd0, 8),
        (64, 0x168, 8),
        (72, 0x170, 4),
        (76, 0xe3, 1),
        (80, 0xa4, 4),
        (84, 0x20, 80),
        (164, 0x78, 24),
        (188, 0x70, 4),
    ] {
        input[dst..dst + count].copy_from_slice(&b.source[src..src + count]);
    }
    input[32..38].copy_from_slice(&b.output[0x140..0x146]);
    put32(&mut input, 40, b.category);
    input
}
pub fn run(b: &mut Buffers, injected_id: u32, stages: &mut impl Stages) -> Result<(), String> {
    b.current.fill(0);
    b.category = 0;
    b.head = 0;
    let cycle = u32at(&b.source, 0x18);
    let mode = b.source[0xb0];
    if u32at(&b.data, 0x16d8) != cycle {
        b.data[0x16d4] = 1;
        put32(&mut b.data, 0x16d8, cycle);
    }
    put16(&mut b.output, 0x123, 0);
    let prior = u32at(&b.data, 0x1678);
    if b.data[0x167c] != 0 && cycle != prior && cycle != prior.wrapping_add(1) {
        b.data[0x167c] = 0;
    }
    if b.source[0xeb] != 0 || mode == 6 {
        b.data[0x167c] = 1;
        put32(&mut b.data, 0x1678, cycle);
    } else if matches!(mode, 3 | 4) {
        if u32at(&b.data, 0x1658) != 0 {
            stages.digital(b)?;
        }
        b.output[0x12b..0x140].copy_from_slice(&b.data[0x16eb..0x1700]);
    } else {
        let mut delta = u32at(&b.source, 0xa4).wrapping_sub(u32at(&b.data, 0x1670)) as i32;
        if delta < 0 {
            delta = delta.wrapping_add(if b.data[0x16ea] == 1 {
                0x1000000
            } else {
                0x10000
            });
        }
        let mut elapsed = u32at(&b.data, 0x1674).wrapping_add(delta as u32);
        let interval = (f32at(&b.source, 0x70) * 6.5536e6_f32) as u32;
        if interval < elapsed {
            elapsed = elapsed.wrapping_sub(interval);
        }
        put32(&mut b.data, 0x1674, elapsed);
        b.data[0x1670..0x1674].copy_from_slice(&b.source[0xa4..0xa8]);
        for axis in 0..2 {
            let incoming = u64at(&b.source, 8 + axis * 8);
            let prior = u64at(&b.data, 0x1698 + axis * 8);
            let chosen = if u32at(&b.data, 0x1658) != 0 && prior != incoming {
                prior
            } else {
                incoming
            };
            put64(&mut b.data, 0x16a8 + axis * 8, chosen);
            put64(&mut b.data, 0x1698 + axis * 8, incoming);
        }
        stages.zero(b)?;
        if stages.track(b)? != 0 {
            reset(b, stages)?;
        } else {
            stages.speed(b, &speed_input(b))?;
            b.data[0x1374..0x1378].copy_from_slice(&b.source[0x124..0x128]);
            stages.reports(b)?;
            if b.output[0x123] != 0 && i32at(&b.data, 0x16c0) > 0 {
                b.data[0x16c9] = b.data[0x16c8];
                b.data[0x16c8] = b.output[0x125];
            }
            b.output[0x12b..0x140].copy_from_slice(&b.data[0x16eb..0x1700]);
            if b.category == 0 && u32at(&b.data, 0x1658) != 0 {
                b.data[0x16eb] = 1;
                b.output[0x12b] = 1;
                reset(b, stages)?;
            }
            put32(&mut b.data, 0x1658, b.category);
            if b.output[0x190] != 0 {
                b.data[0x1680..0x1688].copy_from_slice(&b.output[0x191..0x199]);
            }
        }
    }
    if injected_id != 0 {
        put32(&mut b.data, 0x1664, injected_id);
    }
    b.output[0x118..0x120].copy_from_slice(&b.data[0x1664..0x166c]);
    b.output[0x126] = u8::from(u32at(&b.data, 0x1664) != 0);
    for (dst, src, count) in [(0x120, 0x16d0, 2), (0x127, 0x16cc, 4), (0x18e, 0x16d2, 2)] {
        b.output[dst..dst + count].copy_from_slice(&b.data[src..src + count]);
    }
    let category = u32at(&b.data, 0x1658);
    b.output[0x122] = if category == 5 { 2 } else { category as u8 };
    Ok(())
}
