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
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::centroid::*;
    let v = match q["op"].as_str().ok_or("missing op")? {
        "tail" => json!(tail(get(&q["values"])?, get(&q["centre"])?).to_bits()),
        "active" => json!(active(
            get(&q["values"])?,
            get(&q["centres"])?,
            get(&q["peaks"])?,
            floats(&q["powers"])?,
            get(&q["tail"])?
        )?
        .map(f64::to_bits)),
        "hover" => {
            json!(hover(get(&q["values"])?, get(&q["starts"])?).map(|a| a.map(f32::to_bits)))
        }
        "angles" => json!(coarse_angles(
            f(&q["x"])?,
            f(&q["y"])?,
            floats(&q["scales"])?,
            f(&q["gain"])?
        )?
        .map(f64::to_bits)),
        "convert" => json!(convert(
            f(&q["value"])?,
            f(&q["scale"])?,
            get(&q["count"])?,
            get(&q["enabled"])?,
            get(&q["bypass"])?,
            get(&q["peak"])?,
            get(&q["width"])?,
            get(&q["gap"])?,
            &get::<Vec<u8>>(&q["starts"])?,
            &get::<Vec<u8>>(&q["edges"])?,
            &get::<Vec<u16>>(&q["seam"])?,
            get(&q["flag"])?
        )?),
        "region" => json!(region_index(
            get(&q["axis"])?,
            get(&q["antenna"])?,
            get(&q["counts"])?,
            &get(&q["regions"])?
        )?),
        _ => return Err("unknown centroid op".into()),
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
