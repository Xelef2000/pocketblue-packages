use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn float(v: &Value) -> Result<f64, E> {
    Ok(f64::from_bits(get(v)?))
}
fn floats<const N: usize>(v: &Value) -> Result<[f64; N], E> {
    let raw: Vec<u64> = get(v)?;
    let raw: [u64; N] = raw.try_into().map_err(|_| "invalid float array")?;
    Ok(raw.map(f64::from_bits))
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::tip::{bearing, cosine, Input, Tip};
    if q["op"] == "cosine" {
        return Ok(match cosine(float(&q["angle"])?) {
            Ok(v) => json!({"ok":v.to_bits()}),
            Err(_) => json!({"error":true}),
        });
    }
    if q["op"] == "bearing" {
        return Ok(match bearing(float(&q["x"])?, float(&q["y"])?) {
            Ok(v) => json!({"ok":v.to_bits()}),
            Err(_) => json!({"error":true}),
        });
    }
    let mut s = Tip {
        history: floats(&q["history"])?,
        previous_counter: get(&q["counter"])?,
        entry_field: get(&q["entry"])?,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let r = s.update(Input {
            previous: floats(&a["previous"])?,
            current: floats(&a["current"])?,
            tilt: get(&a["tilt"])?,
            azimuth: get(&a["azimuth"])?,
            counter: get(&a["counter"])?,
            valid: get(&a["valid"])?,
            coefficients: floats(&a["coefficients"])?,
            tilt_threshold: float(&a["threshold"])?,
            angle_alpha: float(&a["angle_alpha"])?,
            tilt_alpha: float(&a["tilt_alpha"])?,
            scale: floats(&a["scale"])?,
        });
        out.push(json!({"history":s.history.map(f64::to_bits),"counter":s.previous_counter,"entry":s.entry_field,"result":match r{Ok((p,b))=>json!({"ok":[json!(p[0]),json!(p[1]),json!(b)]}),Err(_)=>json!({"error":true})}}));
    }
    Ok(json!({"ok":out}))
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
