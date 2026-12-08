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
    use duo2_pen_core::{ink_support::*, signal_clean::Topology};
    let mut data = bytes(&q["data"])?;
    if q["op"] == "ring" {
        let mut state = RingFlow {
            primary: [[0.0; 9]; 2],
            alternate: [[0.0; 9]; 2],
            out: get::<[u64; 2]>(&q["out"])?.map(f64::from_bits),
            tip_delta: get(&q["tip_delta"])?,
            peak_delta: get(&q["peak_delta"])?,
            peaks: get(&q["peaks"])?,
            shifts: get(&q["shifts"])?,
        };
        ring_centroids(
            &mut data,
            &mut state,
            &RingInput {
                raw: get(&q["powers"])?,
                cleaned: get(&q["cleaned"])?,
                tip_centers: get(&q["tip_centers"])?,
                ring_centers: get(&q["ring_centers"])?,
                near: get(&q["near"])?,
                border: get(&q["border"])?,
                object_storage: get(&q["object_storage"])?,
            },
        );
        return Ok(
            json!({"ok":{"data":hex(&data),"primary":state.primary.map(|a|a.map(f64::to_bits)),"alternate":state.alternate.map(|a|a.map(f64::to_bits)),"out":state.out.map(f64::to_bits),"tip_delta":state.tip_delta,"peak_delta":state.peak_delta,"peaks":state.peaks,"shifts":state.shifts}}),
        );
    }
    let source = bytes(&q["source"])?;
    if q["op"] == "seam" {
        let mut out = bytes(&q["out"])?;
        let cfg = SeamConfig {
            mapping: get(&q["mapping"])?,
            limits: get::<[u32; 4]>(&q["limits"])?.map(f32::from_bits),
            curves: get::<[[u32; 2]; 2]>(&q["curves"])?.map(|v| v.map(f32::from_bits)),
            exponent: f32::from_bits(get(&q["exponent"])?),
            scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
            powers: get::<[u32; 2]>(&q["power_coefficients"])?.map(f32::from_bits),
        };
        let error = seam(&mut data, &mut out, &source, &bytes(&q["raw"])?, &cfg).err();
        return Ok(json!({"ok":{"data":hex(&data),"out":hex(&out),"error":error}}));
    }
    let (value, error) = if q["op"] == "border" {
        let cfg = BorderConfig {
            bounds: get(&q["bounds"])?,
            mapping: get(&q["mapping"])?,
            coefficients: get::<[[u32; 2]; 6]>(&q["coefficients"])?.map(|a| a.map(f32::from_bits)),
            limit: f64::from_bits(get(&q["limit"])?),
            high_negative: f64::from_bits(get(&q["high_negative"])?),
            low_clip: get::<[u64; 2]>(&q["low_clip"])?.map(f64::from_bits),
            thresholds: get::<[u32; 2]>(&q["thresholds"])?.map(f32::from_bits),
        };
        match border_centroid(
            &mut data,
            &source,
            get(&q["peak"])?,
            get(&q["other"])?,
            get(&q["axis"])?,
            &cfg,
        ) {
            Ok(v) => (Some(v.to_bits()), None),
            Err(e) => (None, Some(e)),
        }
    } else {
        let regions: Vec<[u8; 2]> = get(&q["regions"])?;
        let lookup: Vec<u8> = get(&q["lookup"])?;
        let cfg = Crop {
            axis: get(&q["axis"])?,
            roi: get(&q["roi"])?,
            topology: Topology {
                bounds: get(&q["bounds"])?,
                regions: &regions,
                antenna_regions: &lookup,
                stitched: q["axis"] == 1,
            },
        };
        (
            None,
            crop(
                &mut data,
                &source,
                &bytes(&q["raw"])?,
                get(&q["peaks"])?,
                get(&q["transmitter"])?,
                &cfg,
            )
            .err(),
        )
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
