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
    use duo2_pen_core::tilt_flow::*;
    let mut data = bytes(&q["data"])?;
    let mut out = bytes(&q["out"])?;
    if q["op"] == "predict" {
        let mut aux = bytes(&q["aux"])?;
        let mut rows = bytes(&q["rows"])?;
        let ids: [Option<String>; 2] = get(&q["models"])?;
        let models = Models {
            outer_present: get(&q["outer_present"])?,
            vendor_present: get(&q["vendor_present"])?,
            programs: ids
                .each_ref()
                .map(|id| id.as_ref().and_then(|id| programs.get(id))),
        };
        let regions: Vec<[u8; 4]> = get(&q["regions"])?;
        let lookup: Vec<u8> = get(&q["lookup"])?;
        let topology = duo2_pen_core::selection::Topology {
            regions: &regions,
            lookup: &lookup,
            stitched: get(&q["stitched"])?,
            flip: [0, 0],
            swap: 0,
        };
        let result = duo2_pen_core::prediction::dispatch(
            &mut data,
            &mut aux,
            &mut rows,
            &duo2_pen_core::prediction::Request {
                model: get(&q["model"])?,
                method: get(&q["method"])?,
                history: get(&q["history"])?,
            },
            &models,
            &topology,
        );
        return Ok(
            json!({"ok":{"data":hex(&data),"aux":hex(&aux),"rows":hex(&rows),"error":result.err()}}),
        );
    }
    if q["op"] == "flow" || q["op"] == "distance" {
        let source = bytes(&q["source"])?;
        let mut aux = bytes(&q["aux"])?;
        let mut scratch = get(&q["scratch"])?;
        let ids: [Option<String>; 2] = get(&q["models"])?;
        let models = Models {
            outer_present: get(&q["outer_present"])?,
            vendor_present: get(&q["vendor_present"])?,
            programs: ids
                .each_ref()
                .map(|id| id.as_ref().and_then(|id| programs.get(id))),
        };
        let (value, error) = if q["op"] == "distance" {
            match ring_distance(&mut data, &source, &mut aux, &mut scratch, &models) {
                Ok(v) => (Some(v), None),
                Err(e) => (None, Some(e)),
            }
        } else {
            let result = duo2_pen_core::tilt_flow::run(
                &mut data,
                &source,
                &mut aux,
                &mut out,
                &mut scratch,
                get(&q["peaks"])?,
                get::<[u64; 2]>(&q["position"])?.map(f64::from_bits),
                &ModelGeometry {
                    geometry: Geometry {
                        ring_margin: f32::from_bits(get(&q["ring_margin"])?),
                        tip_margin: f32::from_bits(get(&q["tip_margin"])?),
                        scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
                        epsilon: f64::from_bits(get(&q["epsilon"])?),
                        degrees: f64::from_bits(get(&q["degrees"])?),
                    },
                    negative_epsilon: f64::from_bits(get(&q["negative_epsilon"])?),
                    enabled: get(&q["enabled"])?,
                },
                &models,
            );
            (None, result.err())
        };
        return Ok(
            json!({"ok":{"data":hex(&data),"out":hex(&out),"aux":hex(&aux),"scratch":scratch,"value":value,"error":error}}),
        );
    }
    let result = if q["op"] == "ring" {
        ring_centroid(&mut data, get(&q["axis"])?, get(&q["peak"])?)
    } else {
        centroid(
            &mut data,
            &mut out,
            get(&q["peaks"])?,
            get::<[u64; 2]>(&q["position"])?.map(f64::from_bits),
            &Geometry {
                ring_margin: f32::from_bits(get(&q["ring_margin"])?),
                tip_margin: f32::from_bits(get(&q["tip_margin"])?),
                scales: get::<[u32; 2]>(&q["scales"])?.map(f32::from_bits),
                epsilon: f64::from_bits(get(&q["epsilon"])?),
                degrees: f64::from_bits(get(&q["degrees"])?),
            },
        )
    };
    Ok(json!({"ok":{"data":hex(&data),"out":hex(&out),"error":result.err()}}))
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
