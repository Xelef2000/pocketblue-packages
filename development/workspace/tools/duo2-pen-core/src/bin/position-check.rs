//! Offline JSONL adapter for retained position stages.
use duo2_pen_core::position::*;
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn ac(v: &Value) -> Result<AlphaConfig, E> {
    Ok(AlphaConfig {
        guard_enabled: get(&v[0])?,
        state1_override: get(&v[1])?,
        final_override: get(&v[2])?,
    })
}
fn alpha(v: &Value) -> Result<Alpha, E> {
    Ok(Alpha {
        counter: get(&v[0])?,
        guard_active: get(&v[1])?,
        delta: get::<[u32; 2]>(&v[2])?.map(f32::from_bits),
    })
}
fn ast(s: &Alpha) -> Value {
    json!([s.counter, s.guard_active, s.delta.map(f32::to_bits)])
}
fn plan(v: &Value) -> Result<Plan, E> {
    Ok(Plan {
        initialize: get(&v[0])?,
        iir: get(&v[1])?,
        kalman: get(&v[2])?,
        mode: get(&v[3])?,
        samples: get(&v[4])?,
    })
}
fn run(q: &Value) -> Result<Value, E> {
    let mut out = Vec::new();
    match q["op"].as_str().ok_or("missing operation")? {
        "alpha" => {
            let c = ac(&q["config"])?;
            let mut s = alpha(&q["state"])?;
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = s.update(
                    &c,
                    get(&a[0])?,
                    get(&a[1])?,
                    get(&a[2])?,
                    get(&a[3])?,
                    get(&a[4])?,
                    get(&a[5])?,
                    get(&a[6])?,
                );
                out.push(json!({"state":ast(&s),"result":match r{Ok(v)=>json!({"ok":v.map(f32::to_bits)}),Err(_)=>json!({"error":true})}}));
            }
        }
        "iir" => {
            let c = &q["config"];
            let c = IirConfig {
                alpha: ac(&c[0])?,
                categories: get(&c[1])?,
                normal_bias: get(&c[2])?,
                special_bias: get(&c[3])?,
                transition_cap: get(&c[4])?,
                transition_samples: get(&c[5])?,
                edge_cap: get(&c[6])?,
            };
            let mut s = Iir {
                alpha: alpha(&q["state"][0])?,
                previous_regions: get(&q["state"][1])?,
                transition_remaining: get(&q["state"][2])?,
            };
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let v = Input {
                    previous: get(&a[0])?,
                    current: get(&a[1])?,
                    previous_state: get(&a[2])?,
                    current_state: get(&a[3])?,
                    category: get(&a[4])?,
                    previous_mode: get(&a[5])?,
                    regions: get(&a[6])?,
                    speeds: get(&a[7])?,
                    report_mode: get(&a[8])?,
                    flags: get(&a[9])?,
                    normal_override: get(&a[10])?,
                    edge_override: get(&a[11])?,
                };
                let r = s.update(&c, &v);
                out.push(json!({"state":[ast(&s.alpha),s.previous_regions,s.transition_remaining],"result":match r{Ok(v)=>json!({"ok":v.map(f32::to_bits)}),Err(_)=>json!({"error":true})}}));
            }
        }
        "selector" => {
            let mut s = Selector {
                mode: get(&q["state"][0])?,
                remaining: get(&q["state"][1])?,
            };
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = s.prepare(
                    get(&a[0])?,
                    get(&a[1])?,
                    get(&a[2])?,
                    get(&a[3])?,
                    get(&a[4])?,
                );
                out.push(json!({"state":[s.mode,s.remaining],"result":match r{Ok(p)=>json!({"ok":[p.initialize,p.iir,p.kalman,p.mode,p.samples]}),Err(_)=>json!({"error":true})}}));
            }
        }
        "blend" => {
            let p = plan(&q["plan"])?;
            if !(1..=2).contains(&p.mode) || p.samples > 10 {
                return Err("invalid plan".into());
            }
            return Ok(json!(p
                .combine(
                    get::<[u64; 2]>(&q["iir"])?.map(f64::from_bits),
                    get::<[u64; 2]>(&q["kalman"])?.map(f64::from_bits)
                )
                .map(f64::to_bits)));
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
