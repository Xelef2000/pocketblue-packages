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
fn run(
    q: &Value,
    programs: &std::collections::HashMap<String, duo2_pen_core::Program>,
) -> Result<Value, E> {
    if q["op"] == "pressure_flow" {
        return run_pressure(q, programs);
    }
    if q["op"] == "beacon" || q["op"] == "analog" {
        return run_outer(q, programs);
    }
    use duo2_pen_core::{feature_flow::*, signal_clean::Topology};
    let mut data = bytes(&q["data"])?;
    let source = bytes(&q["source"])?;
    let raw = bytes(&q["raw"])?;
    let mut aux = bytes(&q["aux"])?;
    let regions: Vec<[u8; 2]> = get(&q["regions"])?;
    let lookup: Vec<u8> = get(&q["lookup"])?;
    let cfg = EdgeConfig {
        topology: Topology {
            bounds: get(&q["bounds"])?,
            regions: &regions,
            antenna_regions: &lookup,
            stitched: get(&q["stitched"])?,
        },
        voltage_reference: f32::from_bits(get(&q["voltage_reference"])?),
        gain: f32::from_bits(get(&q["gain"])?),
        ratio_indices: get(&q["ratio_indices"])?,
        shape_indices: get(&q["shape_indices"])?,
        angle_scale: f64::from_bits(get(&q["angle_scale"])?),
        coefficient_slots: get(&q["coefficient_slots"])?,
        coefficient_present: get(&q["coefficient_present"])?,
        coefficients: get::<[[u32; 2]; 6]>(&q["coefficients"])?.map(|v| v.map(f32::from_bits)),
    };
    if q["op"] == "xgboost" || q["op"] == "ink" || q["op"] == "position" {
        let regions_full: Vec<[u8; 4]> = get(&q["regions_full"])?;
        let ids: [[Option<String>; 2]; 5] = get(&q["models"])?;
        let outer: [bool; 5] = get(&q["outer_present"])?;
        let vendor: [bool; 5] = get(&q["vendor_present"])?;
        let models = std::array::from_fn(|i| duo2_pen_core::tilt_flow::Models {
            outer_present: outer[i],
            vendor_present: vendor[i],
            programs: ids[i]
                .each_ref()
                .map(|id| id.as_ref().and_then(|id| programs.get(id))),
        });
        let mut rows = bytes(&q["rows"])?;
        let mut scratch = get(&q["scratch"])?;
        let pre_topology = cfg.topology;
        let edge_coefficients = cfg.coefficients;
        let cfg = duo2_pen_core::prediction::FlowConfig {
            row_alias: get(&q["row_alias"])?,
            topology: duo2_pen_core::selection::Topology {
                regions: &regions_full,
                lookup: &lookup,
                stitched: u32::from(get::<bool>(&q["stitched"])?),
                flip: [data[0xb6e], data[0xb6f]],
                swap: data[0xb70],
            },
            features: Config {
                edge: cfg,
                scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
                invalid_methods: get(&q["invalid_methods"])?,
            },
            models,
        };
        if q["op"] == "ink" || q["op"] == "position" {
            let settings: Vec<u8> = get(&q["settings"])?;
            let profile: Vec<u8> = get(&q["profile"])?;
            let mut source = bytes(&q["ink_source"])?;
            let mut out = bytes(&q["ink_out"])?;
            let mut scratch = bytes(&q["ink_scratch"])?;
            let mut raw = raw;
            let mut position = get::<[u64; 2]>(&q["position"])?.map(f64::from_bits);
            let mut database: Vec<u8> = get(&q["database"])?;
            let tilt_models = duo2_pen_core::tilt_flow::Models {
                outer_present: outer[1],
                vendor_present: vendor[1],
                programs: ids[1]
                    .each_ref()
                    .map(|id| id.as_ref().and_then(|id| programs.get(id))),
            };
            let config = duo2_pen_core::ink_flow::Config {
                prediction: cfg,
                pre_solver: duo2_pen_core::pre_solver::Config {
                    topology: pre_topology,
                    profile: &profile,
                    settings: &settings,
                },
                border: duo2_pen_core::ink_support::BorderConfig {
                    bounds: get(&q["bounds"])?,
                    mapping: get(&q["border_mapping"])?,
                    coefficients: edge_coefficients,
                    limit: f64::from_bits(get(&q["border_limit"])?),
                    high_negative: f64::from_bits(get(&q["border_high_negative"])?),
                    low_clip: get::<[u64; 2]>(&q["border_low_clip"])?.map(f64::from_bits),
                    thresholds: get::<[u32; 2]>(&q["border_thresholds"])?.map(f32::from_bits),
                },
                tilt: duo2_pen_core::tilt_flow::ModelGeometry {
                    geometry: duo2_pen_core::tilt_flow::Geometry {
                        ring_margin: f32::from_bits(get(&q["ring_margin"])?),
                        tip_margin: f32::from_bits(get(&q["tip_margin"])?),
                        scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
                        epsilon: f64::from_bits(get(&q["epsilon"])?),
                        degrees: f64::from_bits(get(&q["degrees"])?),
                    },
                    negative_epsilon: f64::from_bits(get(&q["negative_epsilon"])?),
                    enabled: get(&q["tilt_enabled"])?,
                },
                tilt_models,
                settings: settings
                    .get(..0xb1e)
                    .ok_or("truncated ink settings")?
                    .try_into()
                    .unwrap(),
                hover_profile: profile
                    .get(..8)
                    .ok_or("truncated ink profile")?
                    .try_into()
                    .unwrap(),
                powers: get::<[u32; 2]>(&q["power_coefficients"])?.map(f32::from_bits),
                tail_allowed: get(&q["tail_allowed"])?,
                near_enabled: get(&q["near_enabled"])?,
                border_enabled: get(&q["border_enabled"])?,
                disable_prediction: get(&q["disable_prediction"])?,
                roi: get(&q["roi"])?,
                border_defaults: bytes(&q["border_defaults"])?,
                history_categories: get(&q["history_categories"])?,
                history_previous: get::<[u64; 2]>(&q["history_previous"])?.map(f64::from_bits),
                report_scales: get::<[u32; 2]>(&q["report_scales"])?.map(f32::from_bits),
            };
            if q["op"] == "position" {
                let mut position_scratch = bytes(&q["position_scratch"])?;
                let config = duo2_pen_core::position_flow::Config {
                    seam: duo2_pen_core::ink_support::SeamConfig {
                        mapping: get(&q["border_mapping"])?,
                        limits: get::<[u32; 4]>(&q["seam_limits"])?.map(f32::from_bits),
                        curves: get::<[[u32; 2]; 2]>(&q["seam_curves"])?
                            .map(|v| v.map(f32::from_bits)),
                        exponent: f32::from_bits(get(&q["seam_exponent"])?),
                        scales: config.report_scales,
                        powers: config.powers,
                    },
                    vendor_shift: get(&q["vendor_shift"])?,
                    vendor_gain: get::<[u32; 4]>(&q["vendor_gain"])?.map(f32::from_bits),
                    vendor_tolerance: get::<[u32; 4]>(&q["vendor_tolerance"])?.map(f32::from_bits),
                    active_thresholds: get(&q["active_thresholds"])?,
                    region_enabled: get(&q["region_enabled"])?,
                    region_width: get(&q["region_width"])?,
                    boundary_enabled: get(&q["boundary_enabled"])?,
                    boundary_offsets: get::<[[u32; 4]; 2]>(&q["boundary_offsets"])?
                        .map(|v| v.map(f32::from_bits)),
                    seam_enabled: get(&q["seam_enabled"])?,
                    tip_coefficients: get::<[u32; 5]>(&q["tip_coefficients"])?.map(f32::from_bits),
                    ink: config,
                };
                if !q["process_query"].is_null() {
                    return run_process_bound(&q["process_query"], &config, q);
                }
                let error = duo2_pen_core::position_flow::run(
                    &mut data,
                    &mut source,
                    &mut raw,
                    &mut out,
                    &mut position_scratch,
                    &mut scratch,
                    &mut database,
                    &config,
                )
                .err();
                return Ok(
                    json!({"ok":{"data":hex(&data),"source":hex(&source),"raw":hex(&raw),"out":hex(&out),"scratch":hex(&scratch),"position_scratch":hex(&position_scratch),"database":database,"error":error}}),
                );
            }
            let error = duo2_pen_core::ink_flow::run(
                &mut data,
                &mut source,
                &mut raw,
                &bytes(&q["center_raw"])?,
                &mut out,
                &mut position,
                &mut scratch,
                &mut database,
                get(&q["ring_centers"])?,
                &config,
            )
            .err();
            return Ok(
                json!({"ok":{"data":hex(&data),"source":hex(&source),"raw":hex(&raw),"out":hex(&out),"position":position.map(f64::to_bits),"scratch":hex(&scratch),"database":database,"error":error}}),
            );
        }
        let error = duo2_pen_core::prediction::flow(
            &mut data,
            &source,
            &raw,
            &mut aux,
            &mut rows,
            &mut scratch,
            get(&q["near"])?,
            get(&q["border"])?,
            &cfg,
        )
        .err();
        return Ok(
            json!({"ok":{"data":hex(&data),"aux":hex(&aux),"rows":hex(&rows),"scratch":scratch,"error":error}}),
        );
    }
    let error = if q["op"] == "flow" {
        duo2_pen_core::feature_flow::run(
            &data,
            &source,
            &raw,
            &mut aux,
            &Request {
                distance: get::<[u64; 2]>(&q["distance"])?.map(f64::from_bits),
                area: get(&q["area"])?,
                near: get(&q["near"])?,
                border: get(&q["border"])?,
                history: get(&q["history"])?,
            },
            &Config {
                edge: cfg,
                scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
                invalid_methods: get(&q["invalid_methods"])?,
            },
        )
        .err()
    } else {
        edge(&data, &source, &raw, &mut aux, &cfg).err()
    };
    Ok(json!({"ok":{"aux":hex(&aux),"error":error}}))
}
// This adapter validates the nested native call against its captured inputs.
// The production adapter is position_flow::Runtime and has no JSON path.
struct CapturedPosition<'a> {
    query: &'a Value,
    programs: &'a std::collections::HashMap<String, duo2_pen_core::Program>,
    raw: [u8; 0x600],
    result: Option<Value>,
    state: Option<[u8; 0xd70]>,
}
impl duo2_pen_core::beacon_flow::Position for CapturedPosition<'_> {
    fn state(&self) -> Option<&[u8; 0xd70]> {
        self.state.as_ref()
    }
    fn raw(&self) -> &[u8; 0x600] {
        &self.raw
    }
    fn run(&mut self, source: &mut [u8; 0x408], out: &mut [u8; 0x128]) -> Result<(), String> {
        if self.query.is_null() {
            return Err("unexpected native position call".into());
        }
        if self.result.is_some() {
            return Err("repeated native position call".into());
        }
        if self.query["ink_source"] != hex(source)
            || self.query["ink_out"] != hex(out)
            || self.query["raw"] != hex(&self.raw)
        {
            return Err("outer flow prepared different position inputs".into());
        }
        let result = run(self.query, self.programs).map_err(|e| e.to_string())?;
        let state = &result["ok"];
        *source = bytes(&state["source"]).map_err(|e| e.to_string())?;
        *out = bytes(&state["out"]).map_err(|e| e.to_string())?;
        self.state = Some(bytes(&state["data"]).map_err(|e| e.to_string())?);
        self.raw = bytes(&state["raw"]).map_err(|e| e.to_string())?;
        let error = state["error"].as_str().map(str::to_owned);
        self.result = Some(result);
        error.map_or(Ok(()), Err)
    }
}
fn run_outer(
    q: &Value,
    programs: &std::collections::HashMap<String, duo2_pen_core::Program>,
) -> Result<Value, E> {
    let mut position = CapturedPosition {
        query: &q["position_query"],
        programs,
        raw: bytes(&q["outer_raw"])?,
        result: None,
        state: None,
    };
    let (data, out, scratch, error) = if q["op"] == "beacon" {
        let mut data = bytes(&q["outer_data"])?;
        let mut out = bytes(&q["outer_out"])?;
        let mut scratch = bytes(&q["outer_scratch"])?;
        let mut detector = duo2_pen_core::blackprint::BlackPrint {
            data: [0; 0x20],
            config: bytes(&q["black_config"])?,
            roi: get(&q["roi"])?,
            thresholds: get(&q["thresholds"])?,
            signals: get(&q["signals"])?,
            peaks: get(&q["peaks"])?,
            second: get(&q["second"])?,
            powers: get(&q["powers"])?,
            dfts: position.raw,
        };
        let antennas: Vec<u8> = get(&q["noise_antennas"])?;
        let input = duo2_pen_core::beacon_flow::Input {
            vendor: get(&q["vendor"])?,
            voltage: get(&q["voltage"])?,
            noise_antennas: &antennas,
            noise_thresholds: get(&q["noise_thresholds"])?,
        };
        let error = duo2_pen_core::beacon_flow::run(
            &mut data,
            &mut detector,
            &bytes(&q["outer_source"])?,
            &mut out,
            &mut scratch,
            &input,
            &mut position,
        )
        .err();
        (hex(&data), hex(&out), hex(&scratch), error)
    } else {
        let mut data = bytes(&q["outer_data"])?;
        let mut out = bytes(&q["outer_out"])?;
        let mut scratch = bytes(&q["outer_scratch"])?;
        let table: [[i32; 8]; 10] = get(&q["table"])?;
        let cfg = duo2_pen_core::analog_pressure::Config {
            antennas: get(&q["antennas"])?,
            vendor: get(&q["vendor"])?,
            voltage: get(&q["voltage"])?,
            table: table.map(|r| duo2_pen_core::pressure::BinCalibration {
                peak: r[0] as u8,
                second: r[1] as u8,
                start: r[2] as u8,
                mode: r[3] as u8,
                coefficients: [r[4] as i16, r[5] as i16, r[6] as i16, r[7] as i16],
            }),
        };
        let error = duo2_pen_core::analog_pressure::run(
            &mut data,
            &mut out,
            &bytes(&q["outer_source"])?,
            &mut scratch,
            &cfg,
            &mut position,
        )
        .err();
        (hex(&data), hex(&out), hex(&scratch), error)
    };
    Ok(
        json!({"ok":{"data":data,"out":out,"scratch":scratch,"position":position.result,"error":error}}),
    )
}

fn run_pressure(
    q: &Value,
    programs: &std::collections::HashMap<String, duo2_pen_core::Program>,
) -> Result<Value, E> {
    let aq = &q["analog_query"];
    let mut position = CapturedPosition {
        query: &aq["position_query"],
        programs,
        raw: if aq.is_null() {
            [0; 0x600]
        } else {
            bytes(&aq["outer_raw"])?
        },
        result: None,
        state: None,
    };
    let table: [[i32; 8]; 10] = get(&q["table"])?;
    let analog = duo2_pen_core::analog_pressure::Config {
        antennas: get(&q["antennas"])?,
        vendor: if aq.is_null() { 0 } else { get(&aq["vendor"])? },
        voltage: if aq.is_null() {
            None
        } else {
            get(&aq["voltage"])?
        },
        table: table.map(|r| duo2_pen_core::pressure::BinCalibration {
            peak: r[0] as u8,
            second: r[1] as u8,
            start: r[2] as u8,
            mode: r[3] as u8,
            coefficients: [r[4] as i16, r[5] as i16, r[6] as i16, r[7] as i16],
        }),
    };
    let cfg = duo2_pen_core::pressure_flow::Config {
        analog,
        squared_threshold: f32::from_bits(get(&q["squared_threshold"])?),
        inverse: get::<[[u32; 5]; 2]>(&q["inverse"])?.map(|r| r.map(f32::from_bits)),
        region: get(&q["region"])?,
        source_token: get(&q["source_token"])?,
        position_alias: get(&q["position_alias"])?,
    };
    let mut data = bytes(&q["data"])?;
    let mut out = bytes(&q["out"])?;
    let mut scratch = bytes(&q["scratch"])?;
    let mut analog_scratch = bytes(&q["analog_scratch"])?;
    let error = duo2_pen_core::pressure_flow::run(
        &mut data,
        &bytes(&q["source"])?,
        &mut out,
        &bytes(&q["digital"])?,
        &mut scratch,
        &mut analog_scratch,
        &cfg,
        &mut position,
    )
    .err();
    Ok(
        json!({"ok":{"data":hex(&data),"out":hex(&out),"scratch":hex(&scratch),"analog_scratch":hex(&analog_scratch),"position":position.result,"error":error}}),
    )
}

fn pressure_calibration(q: &Value) -> Result<duo2_pen_core::pressure_flow::Config, E> {
    let aq = &q["analog_query"];
    let table: [[i32; 8]; 10] = get(&q["table"])?;
    let analog = duo2_pen_core::analog_pressure::Config {
        antennas: get(&q["antennas"])?,
        vendor: if aq.is_null() { 0 } else { get(&aq["vendor"])? },
        voltage: if aq.is_null() {
            None
        } else {
            get(&aq["voltage"])?
        },
        table: table.map(|r| duo2_pen_core::pressure::BinCalibration {
            peak: r[0] as u8,
            second: r[1] as u8,
            start: r[2] as u8,
            mode: r[3] as u8,
            coefficients: [r[4] as i16, r[5] as i16, r[6] as i16, r[7] as i16],
        }),
    };
    let cfg = duo2_pen_core::pressure_flow::Config {
        analog,
        squared_threshold: f32::from_bits(get(&q["squared_threshold"])?),
        inverse: get::<[[u32; 5]; 2]>(&q["inverse"])?.map(|r| r.map(f32::from_bits)),
        region: get(&q["region"])?,
        source_token: get(&q["source_token"])?,
        position_alias: get(&q["position_alias"])?,
    };
    Ok(cfg)
}
fn magnitude_calibration(q: &Value) -> Result<duo2_pen_core::magnitude_flow::Calibration, E> {
    use duo2_pen_core::{magnitude_compensation::Input, magnitude_flow::Calibration};
    let source: [u8; 0x68] = bytes(&q["source"])?;
    let raw = bytes(&q["raw"])?;
    let jnr: [u8; 64] = bytes(&q["jnr"])?;
    let c = &q["calibration"];
    let calibration = Calibration {
        lookup_present: get(&c["lookup_present"])?,
        indices: get(&c["indices"])?,
        axis_lookup: get(&c["axis_lookup"])?,
        sigma: get(&c["sigma"])?,
        peak_policy: get(&c["peak_policy"])?,
        regions: get(&c["regions"])?,
        selected_region: get(&c["selected_region"])?,
        edge_gain: f32::from_bits(get(&c["edge_gain"])?),
        threshold_base: get(&c["threshold_base"])?,
        minimum_multiplier: get(&c["minimum_multiplier"])?,
        radius: get(&c["radius"])?,
        power_indices: get(&c["power_indices"])?,
        compensation_thresholds: get(&c["compensation_thresholds"])?,
        compensation: Input {
            mode: source[0x41],
            axis: 0,
            antenna: 0,
            which: 0,
            local: false,
            shift: get(&c["shift"])?,
            selections: get(&c["selections"])?,
            jnr: jnr[..48].try_into()?,
            raw,
            sigma: 0,
            free: false,
            powers: [0; 2],
            jnr_threshold: 0,
            local_multiplier: get(&c["local_multiplier"])?,
        },
    };
    Ok(calibration)
}
fn run_process_bound(
    q: &Value,
    position: &duo2_pen_core::position_flow::Config<'_>,
    position_query: &Value,
) -> Result<Value, E> {
    use duo2_pen_core::{process_flow, process_runtime};
    let i = &q["initialize"];
    let mag = &q["magnitudes"];
    let beacon = &q["beacon"];
    let zero = &q["analog"];
    let setup = process_runtime::Setup {
        config: bytes(&i["cfg"])?,
        enabled: get(&i["enabled"])?,
        tables: get(&i["tables"])?,
        counts: get(&i["counts"])?,
        regions: get(&i["regions"])?,
        source_token: get(&i["address"])?,
        object_token: get(&q["object_token"])?,
        region: get(&q["region"])?,
        contact: bytes(&q["contact"])?,
        hover_thresholds: get(&q["hover_thresholds"])?,
        power_coefficients: [get::<[[u32; 2]; 2]>(&q["power"]["coefficients"])?
            .map(|r| r.map(f32::from_bits)); 3],
        magnitude_modes: get(&q["magnitude_modes"])?,
        border_defaults: bytes(&q["border_defaults"])?,
        legacy_threshold: get(&q["legacy_threshold"])?,
        legacy_mappings: get(&q["legacy_mappings"])?,
    };
    let magnitude = magnitude_calibration(mag)?;
    let pressure = pressure_calibration(&q["pressure"])?;
    let profile = bytes(&zero["profile"])?;
    let analog = duo2_pen_core::analog_zero::FlowConfig {
        profile: &profile,
        gain: f32::from_bits(get(&zero["gain"])?),
        vendor: get(&zero["vendor"])?,
        output_token: get(&zero["output_token"])?,
    };
    let mut analog_history = duo2_pen_core::analog_zero::History {
        last: get(&q["initial_last"])?,
        values: get::<[u32; 4]>(&q["initial_history"])?.map(f32::from_bits),
    };
    let mut blackprint = duo2_pen_core::blackprint::BlackPrint {
        data: [0; 0x20],
        config: bytes(&beacon["black_config"])?,
        roi: [0; 4],
        thresholds: [0; 2],
        signals: [vec![], vec![]],
        peaks: [0; 2],
        second: [0; 2],
        powers: [0; 2],
        dfts: [0; 0x600],
    };
    let antennas: Vec<u8> = get(&beacon["noise_antennas"])?;
    let mut database: Vec<u8> = get(&q["database"])?;
    let mut scratch = process_runtime::Scratch {
        position: bytes(&position_query["position_scratch"])?,
        ink: bytes(&position_query["ink_scratch"])?,
        beacon: bytes(&beacon["outer_scratch"])?,
        pressure: bytes(&q["pressure"]["scratch"])?,
        analog: bytes(&q["pressure"]["analog_scratch"])?,
    };
    let mut runtime = process_runtime::Runtime {
        calibration: None,
        setup: &setup,
        position: duo2_pen_core::calibration_position::Binding::Fixed(position),
        magnitude: Some(&magnitude),
        pressure: Some(&pressure),
        analog: Some(&analog),
        analog_history: &mut analog_history,
        blackprint: &mut blackprint,
        beacon: Some(duo2_pen_core::beacon_flow::Input {
            vendor: get(&beacon["vendor"])?,
            voltage: get(&beacon["voltage"])?,
            noise_antennas: &antennas,
            noise_thresholds: get(&beacon["noise_thresholds"])?,
        }),
        database: &mut database,
        scratch: &mut scratch,
    };
    let mut b = process_flow::Buffers {
        state: bytes(&q["state"])?,
        output: bytes(&q["output"])?,
        source: bytes(&q["source"])?,
        digital: [0; 0x34],
        magnitude_input: [0; 0x68],
    };
    let error = process_flow::run(&mut b, &mut runtime).err();
    Ok(
        json!({"ok":{"state":hex(&b.state),"output":hex(&b.output),"source":hex(&b.source),"database":database,"last":analog_history.last,"history":analog_history.values.map(f32::to_bits),"error":error}}),
    )
}

fn main() -> Result<(), E> {
    let args: Vec<String> = std::env::args().collect();
    let mut programs = std::collections::HashMap::new();
    if let Some(index) = args.iter().position(|s| s == "--models") {
        let values: std::collections::HashMap<String, Value> = serde_json::from_reader(
            std::fs::File::open(args.get(index + 1).ok_or("missing models path")?)?,
        )?;
        for (id, value) in values {
            programs.insert(id, duo2_pen_core::Program::from_json(&value)?);
        }
    }
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q, &programs) {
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
