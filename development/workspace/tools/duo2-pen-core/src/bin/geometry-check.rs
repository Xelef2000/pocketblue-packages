//! Offline geometry adapter; all floating-point values use exact integer words.
use duo2_pen_core::geometry::*;
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn pair(v: &Value) -> Result<[f64; 2], E> {
    Ok(get::<[u64; 2]>(v)?.map(f64::from_bits))
}
fn run(q: &Value) -> Result<Value, E> {
    let a = &q["args"];
    Ok(match q["op"].as_str().ok_or("missing operation")? {
        "mapping" => json!(
            edge_mapping(get(&a[0])?, get(&a[1])?, get(&a[2])?, get(&a[3])?)?
                .map(|(slot, direction)| (slot, direction.to_bits()))
        ),
        "edge" => json!(edge_position(
            get(&a[0])?,
            f64::from_bits(get(&a[1])?),
            f64::from_bits(get(&a[2])?),
            pair(&a[3])?
        )?
        .to_bits()),
        "combine" => {
            let v = Combination {
                model: get(&a[0])?,
                previous: pair(&a[1])?,
                candidate: pair(&a[2])?,
                coarse: pair(&a[3])?,
                border_centres: pair(&a[4])?,
                selected_border: get(&a[5])?,
                flip_axes: get(&a[6])?,
                swap_axes: get(&a[7])?,
                near_borders: get(&a[8])?,
            };
            let (output, candidate) = v.run()?;
            json!([output.map(f64::to_bits), candidate.map(f64::to_bits)])
        }
        _ => return Err("unknown operation".into()),
    })
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(_) => json!({"error":true}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
