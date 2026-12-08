//! Offline angle/report JSONL adapter. Clock reads are explicitly requested.
use duo2_pen_core::{angles, report_interpolation as report};
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn point(v: &Value) -> Result<report::Point, E> {
    Ok(report::Point {
        xy: get(&v[0])?,
        pressure: f64::from_bits(get(&v[1])?),
    })
}
fn run(q: &Value) -> Result<Value, E> {
    let mut out = Vec::new();
    match q["op"].as_str().ok_or("missing operation")? {
        "smooth" => {
            let v = &q["state"];
            let mut s = angles::Smoother {
                remaining: get(&v[0])?,
                previous_unwrapped: f64::from_bits(get(&v[1])?),
                previous_output: get(&v[2])?,
                history: get::<Vec<u64>>(&v[3])?
                    .into_iter()
                    .map(f64::from_bits)
                    .collect(),
            };
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = s.update(get(&a[0])?, get(&a[1])?, get(&a[2])?);
                out.push(json!({"state":[s.remaining,s.previous_unwrapped.to_bits(),s.previous_output,s.history.iter().map(|v|v.to_bits()).collect::<Vec<_>>()],"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}));
            }
        }
        "gaps" => {
            return Ok(json!(angles::fill_gaps(
                get(&q["history"])?,
                get(&q["value"])?
            )))
        }
        "angle" => {
            return Ok(json!(angles::interpolate(
                get(&q["history"])?,
                get(&q["value"])?,
                get(&q["mode"])?
            )))
        }
        "report" => {
            let a = &q["args"];
            let v = report::interpolate(point(&a[0])?, point(&a[1])?, point(&a[2])?, get(&a[3])?)?;
            return Ok(json!([v.xy, v.pressure.to_bits()]));
        }
        "mode" => {
            let v = &q["state"];
            let mut s = report::Mode {
                mode: get(&v[0])?,
                previous_mode: get(&v[1])?,
                timestamp_ns: get(&v[2])?,
            };
            let a = &q["args"];
            let v = report::Input {
                valid: get(&a[0])?,
                pair: get(&a[1])?,
                category: get(&a[2])?,
                report_state: get(&a[3])?,
                prior_category: get(&a[4])?,
                noisy_mode: get(&a[5])?,
                report_mode: get(&a[6])?,
                hold: get(&a[7])?,
            };
            let times: Vec<i64> = get(&q["times"])?;
            let mut calls = 0;
            let mut needed = false;
            let r = s.update(v, || {
                let index = calls;
                calls += 1;
                match times.get(index) {
                    Some(t) => Ok(*t),
                    None => {
                        needed = true;
                        Err("clock needed".into())
                    }
                }
            });
            if needed {
                return Ok(json!({"need_clock":calls}));
            }
            return Ok(
                json!({"state":[s.mode,s.previous_mode,s.timestamp_ns],"clock_calls":calls,"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}),
            );
        }
        _ => return Err("unsupported operation".into()),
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
            Err(_) => json!({"error":true}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
