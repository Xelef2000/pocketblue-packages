//! Beacon orchestration. Position processing is supplied by the owned runtime.
use crate::{beacon_transfer, blackprint::BlackPrint, snapshot::*};

pub struct Input<'a> {
    pub vendor: u64,
    pub voltage: Option<u32>,
    pub noise_antennas: &'a [u8],
    pub noise_thresholds: [u32; 2],
}
/// The production implementation invokes `position_flow::run` with calibrated state.
pub trait Position {
    fn state(&self) -> Option<&[u8; 0xd70]> {
        None
    }
    fn raw(&self) -> &[u8; 0x600];
    fn run(&mut self, source: &mut [u8; 0x408], out: &mut [u8; 0x128]) -> Result<(), String>;
}
pub fn run(
    data: &mut [u8; 0x30],
    detector: &mut BlackPrint,
    source: &[u8; 0x445],
    out: &mut [u8; 0x128],
    scratch: &mut [u8; 0x850],
    input: &Input<'_>,
    position: &mut impl Position,
) -> Result<(), String> {
    out[0x64] = source[0x30b];
    scratch[..0x2d0].fill(0);
    put16(scratch, 0x2d0, 0);
    beacon_transfer::black_input(source, scratch[..0x2d0].as_mut().try_into().unwrap());
    detector.data.copy_from_slice(&data[..0x20]);
    let mut black_out = [scratch[0x2d0], scratch[0x2d1]];
    let result = detector.update(scratch[..0x2d0].try_into().unwrap(), &mut black_out);
    data[..0x20].copy_from_slice(&detector.data);
    scratch[0x2d0..0x2d2].copy_from_slice(&black_out);
    result?;
    out[0x84..0x86].copy_from_slice(&black_out);
    scratch[0x2e0..0x6e8].fill(0);
    scratch[0x6f0..0x80c].fill(0);
    let (first, last) = scratch.split_at_mut(0x6f0);
    let posin: &mut [u8; 0x408] = first[0x2e0..0x6e8].as_mut().try_into().unwrap();
    let posout: &mut [u8; 0x128] = last[..0x128].as_mut().try_into().unwrap();
    beacon_transfer::position_input(source, posin, input.vendor, input.voltage);
    position.run(posin, posout)?;
    for (target, start, size) in [
        (0x86, 0x80, 1),
        (0x62, 0x62, 2),
        (0x60, 0x60, 2),
        (0x68, 0x64, 8),
        (0x58, 0x58, 8),
        (0x50, 0x50, 8),
        (0x87, 0x81, 1),
        (0x78, 0x74, 8),
        (0x80, 0x7c, 4),
        (0x89, 0x82, 1),
        (0x88, 0x83, 1),
        (0x8a, 0x84, 1),
        (0x8b, 0x85, 1),
        (0x8d, 0x86, 1),
        (0x8e, 0x87, 1),
        (0x120, 0x118, 1),
    ] {
        out[target..target + size].copy_from_slice(&posout[start..start + size]);
    }
    if posout[0x87] != 0 {
        out[0x90..0x120].copy_from_slice(&posout[0x88..0x118]);
    }
    if [1, 2].contains(&source[0x30a]) {
        out[..0x50].copy_from_slice(&posout[..0x50]);
        out[0x70..0x78].copy_from_slice(&posout[0x6c..0x74]);
        data[0x20..0x28].copy_from_slice(&posout[0x6c..0x74]);
    } else {
        out[0x70..0x78].copy_from_slice(&data[0x20..0x28]);
    }
    beacon_transfer::noise(
        source,
        out,
        position.raw(),
        input.noise_antennas,
        input.noise_thresholds,
    )
}
