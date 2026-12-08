use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn bytes<const N: usize>(v: &Value) -> Result<[u8; N], E> {
    let s = v.as_str().ok_or("expected hex")?;
    if s.len() != N * 2 {
        return Err("invalid snapshot size".into());
    }
    let mut out = [0; N];
    for (i, b) in out.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16)?;
    }
    Ok(out)
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn snapshot(s: &duo2_pen_core::kalman::Kalman) -> Value {
    json!([
        s.state.map(|v| v.map(f64::to_bits)),
        s.covariance.map(|v| v.map(f64::to_bits)),
        s.measurement.to_bits(),
        s.speed.to_bits(),
        s.previous_xy.map(f64::to_bits),
        s.previous_counter
    ])
}
fn run(q: &Value, bundle: Option<&duo2_pen_core::calibration_bundle::Bundle>) -> Result<Value, E> {
    use duo2_pen_core::{filter_flow, kalman::Kalman, position};
    let mut data = bytes(&q["data"])?;
    let mut aux = bytes(&q["aux"])?;
    let settings: [u8; 0x2e8] = bytes(&q["settings"])?;
    let f = |offset| f32::from_le_bytes(settings[offset..offset + 4].try_into().unwrap()) as f64;
    let v = &q["kalman"];
    let mut kalman = if v.is_null() {
        None
    } else {
        Some(Kalman {
            state: get::<Option<[u64; 4]>>(&v[0])?.map(|v| v.map(f64::from_bits)),
            covariance: get::<[[u64; 4]; 4]>(&v[1])?.map(|v| v.map(f64::from_bits)),
            measurement: f64::from_bits(get(&v[2])?),
            speed: f64::from_bits(get(&v[3])?),
            previous_xy: get::<[u64; 2]>(&v[4])?.map(f64::from_bits),
            previous_counter: get(&v[5])?,
        })
    };
    let config = filter_flow::Config {
        iir: position::IirConfig {
            alpha: position::AlphaConfig {
                guard_enabled: settings[0x130] != 0,
                state1_override: f(0x170),
                final_override: f(0x128),
            },
            categories: (0..4)
                .map(|i| [f(0x298 + i * 12), f(0x29c + i * 12)])
                .collect(),
            normal_bias: f(0x2bc),
            special_bias: f(0x2d4),
            transition_cap: f(0x2d8),
            transition_samples: settings[0x2e2],
            edge_cap: f(0x2e4),
        },
        speeds: get::<[u32; 2]>(&q["speeds"])?.map(|v| f64::from(f32::from_bits(v))),
        normal_override: get::<Option<u32>>(&q["normal_override"])?
            .map(|v| f64::from(f32::from_bits(v))),
        edge_override: get::<Option<u32>>(&q["edge_override"])?
            .map(|v| f64::from(f32::from_bits(v))),
    };
    if q["op"] == "smoothing" || (q["op"] == "report_pipeline" || q["op"] == "post_runtime") {
        let history: [Vec<u64>; 2] = get(&q["histories"])?;
        let angles = std::array::from_fn(|a| duo2_pen_core::angles::Smoother {
            history: history[a].iter().copied().map(f64::from_bits).collect(),
            ..Default::default()
        });
        let mut state = duo2_pen_core::smoothing_flow::State {
            data,
            kalman,
            angles,
        };
        let mut reports: Vec<[u8; 0xc8]> = q["reports"]
            .as_array()
            .ok_or("missing reports")?
            .iter()
            .map(bytes)
            .collect::<Result<_, _>>()?;
        let incoming: Vec<usize> = get(&q["incoming"])?;
        let cfg = duo2_pen_core::smoothing_flow::Config {
            filter: &config,
            settings: &settings,
            jitter_limit: get(&q["jitter_limit"])?,
            position_offset: get(&q["position_offset"])?,
        };
        if q["op"] == "report_pipeline" || q["op"] == "post_runtime" {
            let tokens: Vec<u64> = get(&q["tokens"])?;
            if tokens.len() != reports.len() {
                return Err("arena size mismatch".into());
            }
            let nodes = tokens
                .iter()
                .copied()
                .zip(reports.iter().copied())
                .map(|(id, data)| {
                    (
                        id,
                        duo2_pen_core::border::Node {
                            next: u64::from_le_bytes(data[0x18..0x20].try_into().unwrap()),
                            data,
                        },
                    )
                })
                .collect();
            let mut pipeline = duo2_pen_core::report_pipeline::Pipeline {
                arena: duo2_pen_core::border::Flow {
                    data: bytes(&q["border_data"])?,
                    config: bytes(&q["border_config"])?,
                    first: get(&q["first"])?,
                    second: get(&q["second"])?,
                    nodes,
                    free_head: get(&q["free_head"])?,
                    allocation_failures: get(&q["allocation_failures"])?,
                },
                interpolation: duo2_pen_core::scheduling::Flow {
                    data: bytes(&q["interp_data"])?,
                    pending: get(&q["interp_pending"])?,
                    profile: duo2_pen_core::scheduling::Profile {
                        weight: f64::from_bits(get(&q["weight"])?),
                        pressure_threshold: get(&q["pressure_threshold"])?,
                        triangle_enabled: get(&q["triangle"])?,
                    },
                    statistics: get(&q["statistics"])?,
                    freed: Vec::new(),
                },
                smoothing: state,
                suspension: duo2_pen_core::support_state::Suspension {
                    pending: get(&q["suspension_pending"])?,
                },
                outbound: duo2_pen_core::outbound::Manager {
                    data: bytes(&q["outbound_data"])?,
                    config: bytes(&q["outbound_config"])?,
                },
                tokens,
            };
            if q["op"] == "post_runtime" {
                let t = &q["track_query"];
                let mut runtime = duo2_pen_core::post_runtime::Runtime {
                    zero: zero_from(&q["zero_query"])?,
                    speed: speed_from(&q["speed_query"])?,
                    track: duo2_pen_core::track_input::Input {
                        data: bytes(&q["post_data"])?,
                        config: bytes(&t["config"])?,
                        scaled: get(&t["scaled"])?,
                        display: bytes(&t["display"])?,
                        offsets: get::<[u32; 2]>(&t["offsets"])?.map(f32::from_bits),
                        split: bytes(&t["split"])?,
                    },
                    track_config: bytes(&t["track_config"])?,
                    reports: pipeline,
                    filter: config,
                    settings,
                    jitter_limit: get(&q["jitter_limit"])?,
                    position_offset: get(&q["position_offset"])?,
                    pressure_enabled: get(&q["pressure_enabled"])?,
                    digital_mappings: [0; 2],
                    digital_thresholds: [0; 2],
                    clock: {
                        let mut times = get::<Vec<i64>>(&q["times"])?.into_iter();
                        move || times.next().ok_or_else(|| "missing post clock".into())
                    },
                };
                if let Some(bundle) = bundle {
                    let object = bundle.manifest["manager"]
                        .as_u64()
                        .ok_or("missing manager")?
                        + 0x530;
                    let data: [u8; 0x1708] = bytes(&q["post_data"])?;
                    // The zero stage's "config" is the current history database
                    // prefix, not immutable calibration. Restore that input state.
                    let zero_data: [u8; 0x2f8] = bytes(&q["zero_query"]["data"])?;
                    let history_address = u64::from_le_bytes(zero_data[8..16].try_into()?);
                    let history: [u8; 0x30] = bytes(&q["zero_query"]["config"])?;
                    if history_address != bundle.symbol("_ZN12PenHistoryDb9mInstanceE")? {
                        return Err("unexpected history binding".into());
                    }
                    let view = duo2_pen_core::calibration_memory::View {
                        memory: &bundle.memory,
                        overlays: vec![
                            duo2_pen_core::calibration_memory::Overlay {
                                address: object,
                                bytes: &data,
                            },
                            duo2_pen_core::calibration_memory::Overlay {
                                address: history_address,
                                bytes: &history,
                            },
                        ],
                    };
                    duo2_pen_core::calibration_post::refresh(bundle, &view, object, &mut runtime)?;
                }
                let mut b = duo2_pen_core::post_flow::Buffers {
                    data: bytes(&q["post_data"])?,
                    output: bytes(&q["post_output"])?,
                    source: bytes(&q["post_source"])?,
                    current: [0; 0xc8],
                    category: 0,
                    head: 0,
                };
                let error =
                    duo2_pen_core::post_flow::run(&mut b, get(&q["injected"])?, &mut runtime).err();
                normalize_post(&mut b.data);
                return Ok(
                    json!({"ok":{"data":hex(&b.data),"output":hex(&b.output),"error":error}}),
                );
            }
            let mut output = bytes(&q["output"])?;
            let current = bytes(&q["current"])?;
            let input = duo2_pen_core::report_pipeline::Input {
                head: get(&q["head"])?,
                noisy_mode: get(&q["noisy"])?,
                acquisition: get(&q["acquisition"])?,
                bounds: get(&q["bounds"])?,
                enabled: get(&q["enabled"])?,
                current: &current,
                smoothing: &cfg,
            };
            let times: Vec<i64> = get(&q["times"])?;
            let mut clocks = 0;
            let mut error = pipeline
                .run(&mut output, &input, || {
                    let v = times
                        .get(clocks)
                        .copied()
                        .ok_or("missing report pipeline clock")?;
                    clocks += 1;
                    Ok(v)
                })
                .err();
            if error.is_none() && clocks != times.len() {
                error = Some("unconsumed report pipeline clock".into());
            }
            return Ok(
                json!({"ok":{"data":hex(&pipeline.smoothing.data),"histories":pipeline.smoothing.angles.each_ref().map(|a|a.history.iter().map(|v|v.to_bits()).collect::<Vec<_>>()),"kalman":pipeline.smoothing.kalman.as_ref().map(snapshot),"reports":pipeline.tokens.iter().map(|id|hex(&pipeline.arena.nodes[id].data)).collect::<Vec<_>>(),"border_data":hex(&pipeline.arena.data),"first":pipeline.arena.first,"second":pipeline.arena.second,"free_head":pipeline.arena.free_head,"allocation_failures":pipeline.arena.allocation_failures,"interp_data":hex(&pipeline.interpolation.data),"interp_pending":pipeline.interpolation.pending,"statistics":pipeline.interpolation.statistics,"suspension_pending":pipeline.suspension.pending,"outbound_data":hex(&pipeline.outbound.data),"output":hex(&output),"error":error}}),
            );
        }
        let error =
            duo2_pen_core::smoothing_flow::run(&mut state, &mut reports, &incoming, &mut aux, &cfg)
                .err();
        return Ok(
            json!({"ok":{"data":hex(&state.data),"aux":hex(&aux),"reports":reports.iter().map(|r|hex(r)).collect::<Vec<_>>(),"kalman":state.kalman.as_ref().map(snapshot),"histories":state.angles.each_ref().map(|a|a.history.iter().map(|v|v.to_bits()).collect::<Vec<_>>()),"error":error}}),
        );
    }
    let result = filter_flow::run(
        &mut data,
        &bytes(&q["report"])?,
        &mut aux,
        &mut kalman,
        &config,
    );
    let (value, error) = match result {
        Ok(v) => (Some(v.map(f64::to_bits)), None),
        Err(e) => (None, Some(e)),
    };
    Ok(
        json!({"ok":{"data":hex(&data),"aux":hex(&aux),"value":value,"error":error,"kalman":kalman.as_ref().map(snapshot)}}),
    )
}

fn zero_from(q: &Value) -> Result<duo2_pen_core::zero_force::Post, E> {
    use duo2_pen_core::{entry::History, pressure::Curve, z_distance::Distance, zero_force::Post};
    let data: [u8; 0x2f8] = bytes(&q["data"])?;
    let coefficients = get::<[[u32; 5]; 2]>(&q["coefficients"])?.map(|r| r.map(f32::from_bits));
    let curve = Curve {
        mode: get(&q["curve"][0])?,
        coefficients: get(&q["curve"][1])?,
    };
    let s = Post {
        data,
        config: bytes(&q["config"])?,
        curve,
        coefficients,
        histories: get(&q["histories"])?,
        distance: Distance {
            data: data[0x100..0x2f0].try_into()?,
            config: bytes(&q["distance_config"])?,
            decay: f64::from_bits(get(&q["decay"])?),
            gain: f64::from_bits(get(&q["gain"])?),
            average_update: None,
        },
        entries: History::from_snapshot(data[0x98..0xe8].try_into()?)?,
        exit_factor: f64::from_bits(get(&q["exit_factor"])?),
        voltage_update: None,
        stats: [0; 0x46],
    };
    Ok(s)
}
fn word(b: &[u8], offset: usize) -> u32 {
    u32::from_le_bytes(b[offset..offset + 4].try_into().unwrap())
}
fn f(v: &Value) -> Result<f32, E> {
    Ok(f32::from_bits(get(v)?))
}
fn fs(v: &Value) -> Result<Vec<f32>, E> {
    Ok(get::<Vec<u32>>(v)?
        .into_iter()
        .map(f32::from_bits)
        .collect())
}
fn speed_from(q: &Value) -> Result<duo2_pen_core::speed::Estimator, E> {
    use duo2_pen_core::speed::{Estimator, Profile, Sample};
    let p = &q["profile"];
    let profile = Profile {
        noise_a: f(&p["noise_a"])?,
        noise_b: f(&p["noise_b"])?,
        min_time: f(&p["min_time"])?,
        max_time: f(&p["max_time"])?,
        position_noise: f(&p["position_noise"])?,
        min_position_noise: f(&p["min_position_noise"])?,
        hysteresis: f(&p["hysteresis"])?,
        max_speed: f(&p["max_speed"])?,
        inverse_max: f(&p["inverse_max"])?,
        data_count: serde_json::from_value(p["data_count"].clone())?,
        speed_count: serde_json::from_value(p["speed_count"].clone())?,
        weights: fs(&p["weights"])?,
    };
    let data: Vec<u8> = serde_json::from_value(q["data"].clone())?;
    if data.len() != 0x98 {
        return Err("expected 152-byte state".into());
    }
    let mut s = Estimator::new(profile, data[0] == 1)?;
    s.stopped = data[0x38] != 0;
    s.frequency = f32::from_bits(word(&data, 0x3c));
    s.speed = f32::from_bits(word(&data, 0x70));
    s.selected = std::array::from_fn(|i| f32::from_bits(word(&data, 0x74 + 4 * i)));
    s.raw_speed = f32::from_bits(word(&data, 0x84));
    s.smooth = f32::from_bits(word(&data, 0x88));
    s.updated = data[0x8c] != 0;
    s.threshold = f32::from_bits(word(&data, 0x90));
    for row in q["history"].as_array().ok_or("missing history")? {
        s.history.push(Sample {
            position: [
                serde_json::from_value(row[0].clone())?,
                serde_json::from_value(row[1].clone())?,
            ],
            noise: [f(&row[2])?, f(&row[3])?],
            timestamp: serde_json::from_value(row[4].clone())?,
        });
    }
    s.speeds = fs(&q["speeds"])?;
    s.times = fs(&q["times"])?;
    for row in q["features"].as_array().ok_or("missing features")? {
        s.features.push(
            fs(row)?
                .try_into()
                .map_err(|_| "expected four feature words")?,
        );
    }
    Ok(s)
}
fn normalize_post(d: &mut [u8; 0x1708]) {
    // Adapter-owned list/vector pointers and ABI Kalman matrix storage.
    for (base, start, end) in [
        (0xcb8, 0x10, 0x58),
        (0xcb8, 0x2d8, 0x2e0),
        (0xcb8, 0x2f0, 0x2f8),
        (0xfb0, 8, 0x38),
        (0xfb0, 0x40, 0x70),
        (0x11a0, 0, 0x20),
        (0x12c0, 0x48, 0x60),
        (0x12c0, 0x78, 0x90),
        (0x12c0, 0xc0, 0x200),
        (0x1510, 0, 0x18),
    ] {
        d[base + start..base + end].fill(0);
    }
}

fn main() -> Result<(), E> {
    let args: Vec<String> = std::env::args().collect();
    let bundle = args
        .iter()
        .position(|s| s == "--calibration")
        .map(|i| {
            duo2_pen_core::calibration_bundle::Bundle::load(std::path::Path::new(
                args.get(i + 1).ok_or("missing calibration path")?,
            ))
        })
        .transpose()?;
    let stream = args.iter().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q, bundle.as_ref()) {
            Ok(v) => v,
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
