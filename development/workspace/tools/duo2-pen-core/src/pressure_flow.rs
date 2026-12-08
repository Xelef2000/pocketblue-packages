//! Full pressure path: input assembly, analog position, digital pressure and output.
use crate::{analog_pressure, beacon_flow::Position, pressure, snapshot::*, stage_io};
pub struct Config {
    pub analog: analog_pressure::Config,
    pub squared_threshold: f32,
    pub inverse: [[f32; 5]; 2],
    pub region: u8,
    pub source_token: u64,
    pub position_alias: Option<usize>,
}
#[allow(clippy::too_many_arguments)]
pub fn run(
    data: &mut [u8; 0x169a],
    source: &[u8; 0x1348],
    out: &mut [u8; 0x180],
    digital: &[u8; 0x34],
    scratch: &mut [u8; 0x530],
    analog_scratch: &mut [u8; 0x560],
    cfg: &Config,
    position: &mut impl Position,
) -> Result<(), String> {
    scratch[..0x528].fill(0);
    if out[0xe1] != 0 {
        out[0xe6] = 0;
        put16(out, 0x74, 0);
        put32(out, 0xd8, 2);
    } else {
        let (incoming, remaining) = scratch.split_at_mut(0x460);
        let incoming: &mut [u8; 0x460] = incoming.try_into().unwrap();
        let result: &mut [u8; 0xc8] = remaining[..0xc8].as_mut().try_into().unwrap();
        stage_io::prepare_pressure(
            data,
            out,
            digital,
            source,
            incoming,
            cfg.region,
            cfg.source_token,
        )?;
        let analog_result = analog_pressure::run(
            data[0x1408..0x1450].as_mut().try_into().unwrap(),
            result,
            incoming,
            analog_scratch,
            &cfg.analog,
            position,
        );
        // The position object may be embedded in the shared processing snapshot.
        // Retain its writes even when the nested stage returns an error.
        if let (Some(offset), Some(state)) = (cfg.position_alias, position.state()) {
            let target = data
                .get_mut(offset..offset.checked_add(0xd70).ok_or("position alias overflow")?)
                .ok_or("position alias outside processing state")?;
            target.copy_from_slice(state);
        }
        analog_result?;
        let (value, contact) = pressure::combine(
            u16at(result, 0),
            pressure::Digital {
                values: std::array::from_fn(|i| i32at(incoming, 0x2a0 + i * 4)),
                bits: incoming[0x2c0..0x2c6].try_into().unwrap(),
                special: incoming[0x316] != 0,
                enabled: incoming[0x318] != 0,
                category: i32at(incoming, 0x2e8),
            },
            f64::from(cfg.squared_threshold),
        );
        put16(result, 0, value);
        put32(result, 4, contact);
        if value != 65535 {
            let curve = pressure::Curve {
                mode: u32at(data, 0x1424),
                coefficients: std::array::from_fn(|i| u16at(data, 0x1428 + i * 2) as i16),
            };
            put16(result, 0, pressure::adjust(value, curve, cfg.inverse)?);
        }
        stage_io::handle_pressure(data, out, result);
    }
    put32(out, 0xa0, u32::MAX);
    Ok(())
}
