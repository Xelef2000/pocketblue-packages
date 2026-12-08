//! Coupled IIR/Kalman selection with explicit retained filter state.
use crate::{kalman::Kalman, position, snapshot::*};
pub struct Config {
    pub iir: position::IirConfig,
    pub normal_override: Option<f64>,
    pub edge_override: Option<f64>,
    pub speeds: [f64; 2],
}
pub fn run(
    data: &mut [u8; 0x258],
    report: &[u8; 0xc8],
    aux: &mut [u8; 0x2e],
    kalman: &mut Option<Kalman>,
    cfg: &Config,
) -> Result<[f64; 2], String> {
    let previous = u32at(data, 0xa4);
    let current = u32at(report, 0xa8);
    let mode = u32at(data, 0x204);
    let remaining = u32at(data, 0x208);
    if previous > 5 || current > 5 || mode > 2 || remaining > 9 {
        return Err("invalid selector input/state".into());
    }
    let regions = [i32at(report, 0x8c), i32at(report, 0x90)];
    let mut selector = position::Selector {
        mode: mode as u8,
        remaining: remaining as u8,
    };
    let plan = selector.prepare(
        previous as u8,
        current as u8,
        regions,
        cfg.speeds,
        u32at(report, 0xc0),
    )?;
    if plan.initialize {
        *kalman = Some(Kalman::default());
    }
    let mut iir = [0.; 2];
    let mut filtered = [0.; 2];
    if plan.iir {
        if data[0xa0] > 20 || data[0xa1] > 1 {
            return Err("Unmodeled alpha guard state".into());
        }
        let mut stage = position::Iir {
            alpha: position::Alpha {
                counter: i32::from(data[0xa0]),
                guard_active: data[0xa1] != 0,
                delta: [f32at(data, 0x98), f32at(data, 0x9c)],
            },
            previous_regions: [i32at(data, 0xa8), i32at(data, 0xac)],
            transition_remaining: data[0xb0],
        };
        iir = stage
            .update(
                &cfg.iir,
                &position::Input {
                    previous: [i32at(data, 0x18), i32at(data, 0x1c)],
                    current: [i32at(report, 0), i32at(report, 4)],
                    previous_state: previous as u8,
                    current_state: current as u8,
                    category: report[0xac] as usize,
                    previous_mode: u32at(data, 0xb4),
                    regions,
                    speeds: cfg.speeds,
                    report_mode: u32at(report, 0xc0),
                    flags: [
                        report[0xb4] != 0,
                        report[0xb5] != 0,
                        report[0xb9] != 0,
                        report[0xba] != 0,
                    ],
                    normal_override: cfg.normal_override,
                    edge_override: cfg.edge_override,
                },
            )?
            .map(f64::from);
        data[0xa0] = stage.alpha.counter as u8;
        data[0xa1] = u8::from(stage.alpha.guard_active);
        for a in 0..2 {
            put32(data, 0x98 + a * 4, stage.alpha.delta[a].to_bits());
            put32(data, 0xa8 + a * 4, stage.previous_regions[a] as u32);
        }
        data[0xb0] = stage.transition_remaining;
    }
    if plan.kalman {
        let stage = kalman
            .as_mut()
            .ok_or("Reference Kalman entered without observed initialization")?;
        let (value, instantaneous) = stage.update(
            [f64::from(i32at(report, 0)), f64::from(i32at(report, 4))],
            report[8],
            f64::from(f32at(report, 12)),
        )?;
        filtered = value;
        if let Some(value) = instantaneous {
            put64(aux, 0x19, value.to_bits());
            aux[0x21] = 1;
        }
    }
    let result = plan.combine(iir, filtered);
    put32(data, 0x204, u32::from(selector.mode));
    put32(data, 0x208, u32::from(selector.remaining));
    Ok(result)
}
