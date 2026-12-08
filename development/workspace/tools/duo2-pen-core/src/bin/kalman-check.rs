//! Offline snapshot adapter; words preserve all finite binary64 state exactly.
use duo2_pen_core::kalman::Kalman;
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn snapshot(s: &Kalman) -> Value {
    json!([
        s.state.map(|v| v.map(f64::to_bits)),
        s.covariance.map(|v| v.map(f64::to_bits)),
        s.measurement.to_bits(),
        s.speed.to_bits(),
        s.previous_xy.map(f64::to_bits),
        s.previous_counter
    ])
}
fn run(q: &Value) -> Result<Value, E> {
    let mut s = Kalman::default();
    let v = &q["state"];
    if !v.is_null() {
        s = Kalman {
            state: get::<Option<[u64; 4]>>(&v[0])?.map(|v| v.map(f64::from_bits)),
            covariance: get::<[[u64; 4]; 4]>(&v[1])?.map(|v| v.map(f64::from_bits)),
            measurement: f64::from_bits(get(&v[2])?),
            speed: f64::from_bits(get(&v[3])?),
            previous_xy: get::<[u64; 2]>(&v[4])?.map(f64::from_bits),
            previous_counter: get(&v[5])?,
        };
    }
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let r = s.update(
            get::<[u64; 2]>(&a[0])?.map(f64::from_bits),
            get(&a[1])?,
            f64::from_bits(get(&a[2])?),
        );
        out.push(json!({"state":snapshot(&s),"result":match r{Ok((xy,speed))=>json!({"ok":[xy.map(f64::to_bits),speed.map(f64::to_bits)]}),Err(_)=>json!({"error":true})}}));
    }
    Ok(json!(out))
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
