//! Postprocessor configuration read from the verified initialized calibration.
use crate::{
    calibration_bundle::Bundle, calibration_memory::View, post_runtime::Runtime, speed::Profile,
};
fn at(p: u64, n: u64) -> Result<u64, String> {
    p.checked_add(n)
        .ok_or_else(|| "post calibration address overflow".into())
}
fn ptr(v: &View<'_>, p: u64, n: u64) -> Result<u64, String> {
    v.u64(at(p, n)?)
}
fn floats<const N: usize>(v: &View<'_>, p: u64) -> Result<[f32; N], String> {
    let mut a = [0.; N];
    for (i, x) in a.iter_mut().enumerate() {
        *x = v.f32(at(p, i as u64 * 4)?)?;
    }
    Ok(a)
}
pub fn speed_profile(bundle: &Bundle, v: &View<'_>) -> Result<Profile, String> {
    let sym = |suffix: &str| bundle.symbol(&format!("_ZN25PenSpeedEstimationManager{suffix}"));
    let f = |suffix: &str| v.f32(sym(suffix)?);
    let data_count = v.u64(sym("23mDataPointsHistoryCountE")?)?;
    let speed_count = v.u64(sym("18mSpeedHistoryCountE")?)?;
    if data_count > 256 || speed_count > 256 {
        return Err("unbounded speed profile".into());
    }
    let weights = ptr(v, sym("20mSpeedHistoryWeightsE")?, 0)?;
    let mut values = Vec::new();
    for i in 0..speed_count {
        values.push(v.f32(at(weights, i * 4)?)?);
    }
    Ok(Profile {
        noise_a: f("27mNoiseLinearFunctionFactorAE")?,
        noise_b: f("27mNoiseLinearFunctionFactorBE")?,
        min_time: f("40mMinTimeDeltaForRoughEstimatorInMillisecE")?,
        max_time: f("40mMaxTimeDeltaForRoughEstimatorInMillisecE")?,
        position_noise: f("25mPositionToNoiseThresholdE")?,
        min_position_noise: f("33mMinValidPositionToNoiseThresholdE")?,
        hysteresis: f("32mFilterEstimatorHysteresisFactorE")?,
        max_speed: f("45mMaxSpeedBeforeQuantizationHimetricToMillisecE")?,
        inverse_max: f("33mInvertMaxSpeedBeforeQuantizationE")?,
        data_count: data_count as usize,
        speed_count: speed_count as usize,
        weights: values,
    })
}
pub fn refresh<C>(
    bundle: &Bundle,
    v: &View<'_>,
    object: u64,
    r: &mut Runtime<C>,
) -> Result<(), String> {
    let cfg = v.u64(object)?;
    r.track.config = v.array(cfg)?;
    r.track.scaled = v.byte(ptr(v, object, 8)?)? != 0;
    r.track.display = v.array(ptr(v, object, 0x20)?)?;
    r.track.offsets = floats(v, ptr(v, object, 0x16e0)?)?;
    r.track.split = v.array(ptr(v, object, 0x1550)?)?;
    r.track_config = v.array(ptr(v, object, 0x1050)?)?;
    r.digital_mappings = v.array(at(cfg, 0x24c)?)?;
    let dc = ptr(v, object, 0x1648)?;
    r.digital_thresholds = [u32::from(v.u16(dc)?), u32::from(v.u16(at(dc, 2)?)?)];
    r.pressure_enabled = v.byte(bundle.symbol("g_IsPenPressureEnabled")?)?;
    let z = at(object, 0xcb8)?;
    let pressure = v.u64(z)?;
    r.zero.config = v.array(ptr(v, z, 8)?)?;
    r.zero.distance.config = v.array(ptr(v, z, 0x100)?)?;
    r.zero.curve.mode = v.u32(at(pressure, 0x1c)?)?;
    for (i, x) in r.zero.curve.coefficients.iter_mut().enumerate() {
        *x = v.u16(at(pressure, 0x20 + i as u64 * 2)?)? as i16;
    }
    for (i, (a, b)) in [(0x1a2a68, 0x1b3c48), (0x1c4fc0, 0x280f78)]
        .into_iter()
        .enumerate()
    {
        for (x, p) in r.zero.coefficients[i].iter_mut().zip([
            a,
            b,
            0x5d1a0 + i as u64 * 8,
            0x53c50 + i as u64 * 8,
            0x5acc0 + i as u64 * 8,
        ]) {
            *x = v.f64(p)? as f32;
        }
    }
    r.zero.distance.decay = v.f64(0x1a2a60)?;
    r.zero.distance.gain = v.f64(0x24ddd0)?;
    r.zero.exit_factor = v.f64(0x26f978)?;
    r.reports.arena.config = v.array(ptr(v, object, 0x1098)?)?;
    r.reports.outbound.config = v.array(ptr(v, object, 0x1550)?)?;
    let interp = ptr(v, object, 0x11a0)?;
    r.reports.interpolation.profile = crate::scheduling::Profile {
        weight: f64::from(v.f32(at(interp, 0x30)?)?),
        pressure_threshold: v.u16(at(interp, 0x6c)?)?,
        triangle_enabled: v.byte(at(interp, 0x8b)?)?,
    };
    let smoothing = ptr(v, object, 0x12c0)?;
    r.settings = v.array(smoothing)?;
    let f = |n| v.f32(at(smoothing, n)?).map(f64::from);
    let mut categories = Vec::new();
    for i in 0..4 {
        categories.push([f(0x298 + i * 12)?, f(0x29c + i * 12)?]);
    }
    let cli = bundle.symbol("_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE")?;
    r.filter = crate::filter_flow::Config {
        iir: crate::position::IirConfig {
            alpha: crate::position::AlphaConfig {
                guard_enabled: r.settings[0x130] != 0,
                state1_override: f(0x170)?,
                final_override: f(0x128)?,
            },
            categories,
            normal_bias: f(0x2bc)?,
            special_bias: f(0x2d4)?,
            transition_cap: f(0x2d8)?,
            transition_samples: r.settings[0x2e2],
            edge_cap: f(0x2e4)?,
        },
        speeds: floats::<2>(v, at(ptr(v, object, 0x12d0)?, 0x50)?)?.map(f64::from),
        edge_override: if v.byte(at(cli, 4)?)? != 0 {
            Some(f64::from(v.f32(cli)?))
        } else {
            None
        },
        normal_override: if v.byte(at(cli, 12)?)? != 0 {
            Some(f64::from(v.f32(at(cli, 8)?)?))
        } else {
            None
        },
    };
    r.jitter_limit =
        v.u32(bundle.symbol("_ZN28HastaPostProcessingSmoothing29mJitterRestrictorCounterLimitE")?)?;
    let offset =
        bundle.symbol("_ZN28HastaPostProcessingSmoothing27mCliPenPositionOffsetConfigE")?;
    r.position_offset = [v.u32(offset)? as i32, v.u32(at(offset, 4)?)? as i32];
    r.speed.set_profile(speed_profile(bundle, v)?)?;
    Ok(())
}

/// Construct owned containers from an initialized, pre-input postprocessor.
/// Refuse snapshots with queued reports or history: those require explicit state restoration.
pub fn initialize<C>(
    bundle: &Bundle,
    v: &View<'_>,
    object: u64,
    clock: C,
) -> Result<Runtime<C>, String> {
    use crate::{
        border, entry, filter_flow, kalman, outbound, position, pressure, report_pipeline,
        scheduling, smoothing_flow, support_state, track_input, z_distance, zero_force,
    };
    use std::collections::BTreeMap;
    let data: [u8; 0x1708] = v.array(object)?;
    for offset in [0xcc8, 0xce0, 0xcf8, 0xfb8, 0xfd0] {
        let head = at(object, offset)?;
        if v.u64(head)? != head || v.u64(at(head, 8)?)? != head || v.u64(at(head, 16)?)? != 0 {
            return Err("startup requires empty postprocessor history".into());
        }
    }
    for offset in [0xff0, 0x1008, 0x1308, 0x1338] {
        let start = v.u64(at(object, offset)?)?;
        if v.u64(at(object, offset + 8)?)? != start {
            return Err("startup requires empty postprocessor vectors".into());
        }
    }
    for offset in [0x11b0, 0x1518] {
        if v.u64(at(object, offset)?)? != 0 {
            return Err("startup requires no pending reports".into());
        }
    }
    if data[0x10b5] != 0 {
        return Err("startup requires no retained border reports".into());
    }
    let mut nodes = BTreeMap::new();
    let mut tokens = Vec::new();
    for i in 0..16 {
        let token = at(object, 0x28 + i * 0xc8)?;
        let report = v.array(token)?;
        nodes.insert(
            token,
            border::Node {
                data: report,
                next: v.u64(at(token, 0x18)?)?,
            },
        );
        tokens.push(token);
    }
    // The initialized free chain must own every report exactly once.
    let free_head = v.u64(at(object, 0xca8)?)?;
    let mut token = free_head;
    let mut seen = std::collections::BTreeSet::new();
    while token != 0 {
        if !seen.insert(token) {
            return Err("cyclic startup report pool".into());
        }
        token = nodes
            .get(&token)
            .ok_or("startup report token outside arena")?
            .next;
    }
    if seen.len() != 16 {
        return Err("startup report pool is incomplete".into());
    }
    let zero_data = v.array::<0x2f8>(at(object, 0xcb8)?)?;
    let mut r = Runtime {
        zero: zero_force::Post {
            data: zero_data,
            config: [0; 0x30],
            curve: pressure::Curve {
                mode: 0,
                coefficients: [0; 4],
            },
            coefficients: [[0.; 5]; 2],
            histories: std::array::from_fn(|_| Vec::new()),
            distance: z_distance::Distance {
                data: zero_data[0x100..0x2f0].try_into().unwrap(),
                config: [0; 0x18],
                decay: 0.,
                gain: 0.,
                average_update: None,
            },
            entries: entry::History::from_snapshot(zero_data[0x98..0xe8].try_into().unwrap())?,
            exit_factor: 0.,
            voltage_update: None,
            stats: [0; 0x46],
        },
        track: track_input::Input {
            data,
            config: [0; 0x280],
            scaled: false,
            display: [0; 0x58],
            offsets: [0.; 2],
            split: [0; 0x90],
        },
        track_config: [0; 0x30],
        speed: crate::speed::Estimator::new(speed_profile(bundle, v)?, data[0xfb0] == 1)?,
        reports: report_pipeline::Pipeline {
            arena: border::Flow {
                data: v.array(at(object, 0x1090)?)?,
                config: [0; 0x20],
                first: v.u64(at(object, 0x10a0)?)?,
                second: v.u64(at(object, 0x10a8)?)?,
                nodes,
                free_head,
                allocation_failures: v.u32(at(object, 0xcb0)?)?,
            },
            interpolation: scheduling::Flow {
                data: v.array(at(object, 0x11a0)?)?,
                pending: Vec::new(),
                profile: scheduling::Profile {
                    weight: 0.,
                    pressure_threshold: 0,
                    triangle_enabled: 0,
                },
                statistics: [0; 4],
                freed: Vec::new(),
            },
            smoothing: smoothing_flow::State {
                data: v.array(at(object, 0x12c0)?)?,
                kalman: Some(kalman::Kalman::default()),
                angles: Default::default(),
            },
            suspension: support_state::Suspension {
                pending: Vec::new(),
            },
            outbound: outbound::Manager {
                data: v.array(at(object, 0x1528)?)?,
                config: [0; 0x90],
            },
            tokens,
        },
        filter: filter_flow::Config {
            iir: position::IirConfig {
                alpha: position::AlphaConfig {
                    guard_enabled: false,
                    state1_override: 0.,
                    final_override: 0.,
                },
                categories: Vec::new(),
                normal_bias: 0.,
                special_bias: 0.,
                transition_cap: 0.,
                transition_samples: 0,
                edge_cap: 0.,
            },
            speeds: [0.; 2],
            normal_override: None,
            edge_override: None,
        },
        settings: [0; 0x2e8],
        jitter_limit: 0,
        position_offset: [0; 2],
        pressure_enabled: 0,
        digital_mappings: [0; 2],
        digital_thresholds: [0; 2],
        clock,
    };
    // Initialized speed scalars are part of the template, not retained queues.
    let s = &mut r.speed;
    s.stopped = data[0xfe8] != 0;
    s.frequency = v.f32(at(object, 0xfec)?)?;
    s.speed = v.f32(at(object, 0x1020)?)?;
    s.selected = floats(v, at(object, 0x1024)?)?;
    s.raw_speed = v.f32(at(object, 0x1034)?)?;
    s.smooth = v.f32(at(object, 0x1038)?)?;
    s.updated = data[0x103c] != 0;
    s.threshold = v.f32(at(object, 0x1040)?)?;
    refresh(bundle, v, object, &mut r)?;
    Ok(r)
}
