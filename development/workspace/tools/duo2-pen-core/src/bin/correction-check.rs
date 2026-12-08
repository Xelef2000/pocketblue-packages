//! Offline JSONL correction snapshot adapter.
use duo2_pen_core::correction::{Jitter, Offset};
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn run(q: &Value) -> Result<Value, E> {
    let mut out = Vec::new();
    let v = &q["state"];
    match q["op"].as_str().ok_or("missing operation")? {
        "offset" => {
            let mut s = Offset {
                offset: get::<[u32; 2]>(&v[0])?.map(f32::from_bits),
                valid: get(&v[1])?,
                pending_reset: get(&v[2])?,
            };
            let alpha = f32::from_bits(get(&q["alpha"])?);
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = s.update(
                    alpha,
                    get(&a[0])?,
                    get(&a[1])?,
                    get(&a[2])?,
                    get(&a[3])?,
                    get(&a[4])?,
                    get(&a[5])?,
                    get(&a[6])?,
                );
                out.push(json!({"state":[s.offset.map(f32::to_bits),s.valid,s.pending_reset],"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}));
            }
        }
        "jitter" => {
            let mut s = Jitter {
                anchor: get(&v[0])?,
                candidate: get(&v[1])?,
                count: get(&v[2])?,
                active: get(&v[3])?,
            };
            let thresholds: Vec<u32> = get(&q["thresholds"])?;
            let limit = get(&q["limit"])?;
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = s.update(
                    &thresholds,
                    limit,
                    get(&a[0])?,
                    get(&a[1])?,
                    get(&a[2])?,
                    get(&a[3])?,
                    get(&a[4])?,
                );
                out.push(json!({"state":[s.anchor,s.candidate,s.count,s.active],"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}));
            }
        }
        _ => return Err("unknown operation".into()),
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
