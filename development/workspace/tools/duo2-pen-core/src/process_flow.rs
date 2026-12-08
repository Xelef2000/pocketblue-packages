//! Processing order over owned state. Stage implementations provide the signal
//! algorithms; this module owns detection state and dispatch, with no ABI pointers.
use crate::snapshot::*;
pub struct Buffers {
    pub state: [u8; 0x169a],
    pub output: [u8; 0x180],
    pub source: [u8; 0x1352],
    pub digital: [u8; 0x34],
    pub magnitude_input: [u8; 0x68],
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Initialize,
    BeaconCopy,
    NoDetection,
    Hover,
    CommonPosition,
    Magnitudes,
    BeaconSnr,
    AnalogZero,
    Legacy,
    Pressure,
    Reset,
}
pub trait Stages {
    fn execute(&mut self, stage: Stage, buffers: &mut Buffers) -> Result<(), String>;
    fn contact_config(&self) -> [u8; 0xd];
}
pub fn contact(digital: &[u8; 0x34], previous: u8, cfg: &[u8; 0xd]) -> u32 {
    let first = i32at(digital, 0);
    let second = i32at(digital, 4);
    let value =
        if cfg[12] != 0 && digital[0x29] != 1 && i64::from(first).abs() < i64::from(second).abs() {
            second
        } else {
            first
        };
    let retained = matches!(previous, 2 | 4);
    let upper =
        i16::from_le_bytes(cfg[if retained { 8..10 } else { 6..8 }].try_into().unwrap()) as i32;
    let lower = i16::from_le_bytes(
        cfg[if retained { 4..6 } else { 10..12 }]
            .try_into()
            .unwrap(),
    ) as i32;
    if upper < value {
        1
    } else if value < lower {
        0
    } else {
        2
    }
}
pub fn run(b: &mut Buffers, stages: &mut impl Stages) -> Result<(), String> {
    b.digital.fill(0);
    b.magnitude_input.fill(0);
    stages.execute(Stage::Initialize, b)?;
    b.state[0x4c..0x58].copy_from_slice(&b.source[0x12ec..0x12f8]);
    let mut mode = b.source[0x12f8];
    if mode > 8 {
        return Err("processing mode outside state arrays".into());
    }
    b.state[0x58] = mode;
    b.state[0xa4] = b.source[0x1344];
    let offset = mode as usize * 4;
    b.state[0x80 + offset..0x84 + offset]
        .copy_from_slice(&b.source[0x1320 + offset..0x1324 + offset]);
    b.state[0x5c + offset..0x60 + offset]
        .copy_from_slice(&b.source[0x12fc + offset..0x1300 + offset]);
    if b.source[0x20] != 0 {
        put32(&mut b.state, 0x80 + offset, 3);
        if mode < 5 && (1 << mode) & 0x16 != 0 {
            put32(&mut b.state, 0x5c + offset, 3);
        }
    }
    b.output[0xb0] = mode;
    b.output[0xd0..0xd4].copy_from_slice(&b.state[0x5c + offset..0x60 + offset]);
    b.output[0xd4..0xd8].copy_from_slice(&b.state[0x80 + offset..0x84 + offset]);
    if mode < 3 {
        stages.execute(Stage::BeaconCopy, b)?;
        if b.output[0xb0] == 0 {
            b.state.copy_within(0x18..0x28, 0x28);
        }
        mode = b.output[0xb0];
    }
    let incoming = b.source[0x18];
    if incoming > 8 {
        return Err("incoming processing mode outside state arrays".into());
    }
    let inactive = u32at(&b.state, 0x5c + incoming as usize * 4).wrapping_sub(2) < 3;
    if mode == 5 && inactive {
        put16(&mut b.output, 0x74, 0);
    }
    if inactive || u32at(&b.state, 0x54) != 1 {
        return stages.execute(Stage::NoDetection, b);
    }
    match mode {
        0..=2 => {
            stages.execute(Stage::Hover, b)?;
            stages.execute(Stage::CommonPosition, b)?;
            if mode == 0 {
                if i32at(&b.output, 0xd4) < 2 {
                    stages.execute(Stage::Magnitudes, b)?;
                }
                let value = contact(&b.digital, b.source[0x19], &stages.contact_config());
                put32(&mut b.output, 0xd8, value);
                stages.execute(Stage::BeaconSnr, b)?;
            } else {
                stages.execute(Stage::BeaconSnr, b)?;
                stages.execute(Stage::Magnitudes, b)?;
                let value = contact(&b.digital, b.source[0x19], &stages.contact_config());
                put32(&mut b.output, 0xd8, value);
                stages.execute(Stage::AnalogZero, b)?;
            }
        }
        3 => stages.execute(Stage::Legacy, b)?,
        4 => stages.execute(Stage::Magnitudes, b)?,
        5 => {
            stages.execute(Stage::CommonPosition, b)?;
            if i32at(&b.output, 0xd4) < 2 {
                stages.execute(Stage::Magnitudes, b)?;
            }
            stages.execute(Stage::Pressure, b)?;
        }
        7 => stages.execute(Stage::Reset, b)?,
        8 => stages.execute(Stage::NoDetection, b)?,
        _ => {}
    }
    Ok(())
}
