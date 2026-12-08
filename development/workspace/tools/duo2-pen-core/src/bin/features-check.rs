use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn f(v: &Value) -> Result<f64, E> {
    Ok(f64::from_bits(get(v)?))
}
fn floats<const N: usize>(v: &Value) -> Result<[f64; N], E> {
    let raw: Vec<u64> = get(v)?;
    let raw: [u64; N] = raw.try_into().map_err(|_| "invalid float array")?;
    Ok(raw.map(f64::from_bits))
}
fn singles<const N: usize>(v: &Value) -> Result<[f32; N], E> {
    let raw: Vec<u32> = get(v)?;
    let raw: [u32; N] = raw.try_into().map_err(|_| "invalid float array")?;
    Ok(raw.map(f32::from_bits))
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::features::*;
    let v = match q["op"].as_str().ok_or("missing op")? {
        "ring" => json!(normalize_ring(get(&q["samples"])?).map(f64::to_bits)),
        "voltage" => json!(
            voltage(f(&q["voltage"])?, f(&q["reference"])?, get(&q["signals"])?)?
                .map(|s| s.map(|a| a.map(f64::to_bits)))
        ),
        "model" => {
            let v = model(
                floats(&q["tip"])?,
                floats(&q["slope"])?,
                floats(&q["moment"])?,
                f(&q["coarse"])?,
                f(&q["ring_position"])?,
                get(&q["reference"])?,
                get(&q["antenna"])?,
                get(&q["offset"])?,
                f(&q["auxiliary"])?,
            )?;
            json!(v
                .into_iter()
                .map(|(k, v)| (k.to_string(), json!(v.to_bits())))
                .collect::<serde_json::Map<_, _>>())
        }
        "edge" => json!(edge_ratios(
            floats(&q["tip"])?,
            floats(&q["cross"])?,
            floats(&q["ring"])?,
            f(&q["far"])?,
            f(&q["gain"])?
        )?
        .map(f64::to_bits)),
        "cross" => json!(cross(floats(&q["tip"])?, floats(&q["ring"])?)?.map(f64::to_bits)),
        "tip" => {
            let r = normalize_tip(
                floats(&q["amplitudes"])?,
                get(&q["methods"])?,
                floats(&q["history"])?,
                get(&q["active"])?,
                get(&q["phase"])?,
            )?;
            json!([
                json!(r.value.to_bits()),
                json!(r.history.map(f64::to_bits)),
                json!(r.active),
                json!(r.methods)
            ])
        }
        "moments" => {
            json!(moments(singles(&q["values"])?, singles(&q["previous"])?).map(f32::to_bits))
        }
        "features" => json!(
            analog_features(singles(&q["moments"])?, floats(&q["offsets"])?).map(f32::to_bits)
        ),
        "quadratic" => json!(quadratic(singles(&q["values"])?)
            .into_iter()
            .map(f32::to_bits)
            .collect::<Vec<_>>()),
        _ => return Err("unknown feature op".into()),
    };
    Ok(json!({"ok":v}))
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
