//! Offline differential adapter for pressure interpolation and exit disposition.
use duo2_pen_core::interpolation::{Report, State};
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn run(q: &Value) -> Result<Value, E> {
    let (c, t, step, awaiting, recovery) = get::<(u16, u16, i16, u8, u8)>(&q["state"])?;
    let mut s = State {
        current: c,
        target: t,
        step,
        awaiting,
        recovery,
    };
    let mut reports = Vec::new();
    for r in q["reports"].as_array().ok_or("missing reports")? {
        let (pressure, flags, category, xy, window) = get::<(u16, u8, u32, [i32; 2], u32)>(r)?;
        reports.push(Report {
            pressure,
            flags,
            category,
            xy,
            window,
        });
    }
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let result = match a[0].as_str().ok_or("missing operation")? {
            "sample" => {
                let index: usize = get(&a[1])?;
                s.sample(
                    reports.get_mut(index).ok_or("invalid report index")?,
                    get(&a[2])?,
                    get(&a[3])?,
                );
                Value::Null
            }
            "update" => {
                let h: Vec<usize> = get(&a[2])?;
                s.update(
                    &mut reports,
                    get(&a[1])?,
                    &h,
                    get(&a[3])?,
                    get(&a[4])?,
                    get(&a[5])?,
                )?;
                Value::Null
            }
            "exit" => {
                let h: Vec<usize> = get(&a[1])?;
                let e = s.exit(&mut reports, &h, get(&a[2])?, get(&a[3])?)?;
                json!([e.pending, e.actions, e.missing])
            }
            _ => return Err("unsupported report operation".into()),
        };
        out.push(json!({"state":[s.current,s.target,s.step,s.awaiting,s.recovery],"reports":reports.iter().map(|r|json!([r.pressure,r.flags,r.category,r.xy,r.window])).collect::<Vec<_>>(),"result":result}));
    }
    Ok(json!(out))
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|a| a == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{result}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
