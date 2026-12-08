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
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::{pre_solver::*, signal_clean::Topology};
    let mut data = bytes(&q["data"])?;
    if q["op"] == "prels" || q["op"] == "axis" || q["op"] == "ring" {
        let mut source = bytes(&q["source"])?;
        let raw = bytes(&q["raw"])?;
        let result = if q["op"] == "ring" {
            ring_validation(
                &mut data,
                &source,
                &raw,
                &RingValidation {
                    tip: get::<[u64; 2]>(&q["tip"])?.map(f64::from_bits),
                    ring: get::<[u64; 2]>(&q["ring"])?.map(f64::from_bits),
                    peaks: get(&q["peaks"])?,
                    deltas: get(&q["deltas"])?,
                    tolerance: f32::from_bits(get(&q["tolerance"])?),
                    threshold: get(&q["threshold"])?,
                    angle: f32::from_bits(get(&q["angle"])?),
                },
            )
        } else {
            let regions: Vec<[u8; 2]> = get(&q["regions"])?;
            let lookup: Vec<u8> = get(&q["lookup"])?;
            let profile: Vec<u8> = get(&q["profile"])?;
            let settings: Vec<u8> = get(&q["settings"])?;
            let cfg = Config {
                topology: Topology {
                    bounds: get(&q["bounds"])?,
                    regions: &regions,
                    antenna_regions: &lookup,
                    stitched: get(&q["topology_stitched"])?,
                },
                profile: &profile,
                settings: &settings,
            };
            if q["op"] == "axis" {
                per_axis(
                    &mut data,
                    &source,
                    &raw,
                    get(&q["axis"])?,
                    get(&q["peak"])?,
                    get(&q["stitched"])?,
                    &cfg,
                )
            } else {
                duo2_pen_core::pre_solver::run(
                    &mut data,
                    &mut source,
                    &raw,
                    get(&q["peaks"])?,
                    get(&q["stitched"])?,
                    &cfg,
                )
            }
        };
        let (value, error) = match result {
            Ok(v) => (Some(v), None),
            Err(e) => (None, Some(e)),
        };
        return Ok(
            json!({"ok":{"data":hex(&data),"source":hex(&source),"value":value,"error":error}}),
        );
    }
    let result = if q["op"] == "phase" {
        let p = Phase {
            bins: get(&q["bins"])?,
            flags: get(&q["flags"])?,
            axis: get(&q["axis"])?,
            transmitter: get(&q["transmitter"])?,
            selector: get(&q["selector"])?,
            peak: get(&q["peak"])?,
            threshold: get(&q["threshold"])?,
            angle: f32::from_bits(get(&q["angle"])?),
        };
        phase(&mut data, &bytes(&q["raw"])?, &p)
    } else {
        let regions: Vec<[u8; 2]> = get(&q["regions"])?;
        let lookup: Vec<u8> = get(&q["lookup"])?;
        let topology = Topology {
            bounds: get(&q["bounds"])?,
            regions: &regions,
            antenna_regions: &lookup,
            stitched: get(&q["topology_stitched"])?,
        };
        trend(
            &mut data,
            get(&q["powers"])?,
            get(&q["axis"])?,
            get(&q["peak"])?,
            get(&q["stitched"])?,
            get(&q["puc"])?,
            &topology,
            get(&q["threshold"])?,
        )
    };
    let (value, error) = match result {
        Ok(v) => (Some(v), None),
        Err(e) => (None, Some(e)),
    };
    Ok(json!({"ok":{"data":hex(&data),"value":value,"error":error}}))
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q) {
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
