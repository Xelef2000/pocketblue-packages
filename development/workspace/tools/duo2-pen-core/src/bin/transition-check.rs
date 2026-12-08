//! Offline snapshot adapter for method-transition corrections.
use duo2_pen_core::transition_correction::{
    triangle, Retained, RetainedInput, Triangle, TriangleInput,
};
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn result<T: serde::Serialize>(v: Result<T, String>) -> Value {
    match v {
        Ok(v) => json!({"ok":v}),
        Err(_) => json!({"error":true}),
    }
}
fn run(q: &Value) -> Result<Value, E> {
    let op = q["op"].as_str().ok_or("missing operation")?;
    if op == "leaf" {
        let a = &q["args"];
        return Ok(result(triangle(
            get(&a[0])?,
            get(&a[1])?,
            get(&a[2])?,
            f64::from_bits(get(&a[3])?),
            get(&a[4])?,
        )));
    }
    let v = &q["state"];
    let mut out = Vec::new();
    if op == "triangle" {
        let mut s = Triangle {
            methods: get(&v[0])?,
            candidates: get(&v[1])?,
            delta: get(&v[2])?,
            active: get(&v[3])?,
        };
        for a in q["actions"].as_array().ok_or("missing actions")? {
            let r = if a["select"].as_bool() == Some(true) {
                result(s.select(
                    get(&a["enabled"])?,
                    get(&a["methods"])?,
                    get(&a["candidates"])?,
                    get(&a["statistics"])?,
                ))
            } else {
                result(s.update(TriangleInput {
                    xy: get(&a["xy"])?,
                    report_state: get(&a["report_state"])?,
                    enabled: get(&a["enabled"])?,
                    methods: get(&a["methods"])?,
                    candidates: get(&a["candidates"])?,
                    previous_xy: get(&a["previous_xy"])?,
                    current_xy: get(&a["current_xy"])?,
                    weight: f64::from_bits(get(&a["weight"])?),
                    statistics: get(&a["statistics"])?,
                }))
            };
            out.push(json!({"state":[s.methods,s.candidates,s.delta,s.active],"result":r}));
        }
    } else if op == "retained" {
        let mut s = Retained {
            retained: get(&v[0])?,
            previous: get(&v[1])?,
            previous_xy: get(&v[2])?,
            methods: get(&v[3])?,
        };
        for a in q["actions"].as_array().ok_or("missing actions")? {
            let r = s.update(RetainedInput {
                category: get(&a["category"])?,
                report_state: get(&a["report_state"])?,
                valid: get(&a["valid"])?,
                hold: get(&a["hold"])?,
                xy: get(&a["xy"])?,
                correction: get(&a["correction"])?,
                methods: get(&a["methods"])?,
                mode: get(&a["mode"])?,
                previous_mode: get(&a["previous_mode"])?,
                prior_category: get(&a["prior_category"])?,
                weight: f64::from_bits(get(&a["weight"])?),
            });
            out.push(
                json!({"state":[s.retained,s.previous,s.previous_xy,s.methods],"result":result(r)}),
            );
        }
    } else {
        return Err("unknown operation".into());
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
