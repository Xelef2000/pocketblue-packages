use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn bytes<const N: usize>(v: &Value) -> Result<[u8; N], E> {
    let s = v.as_str().ok_or("expected hex")?;
    if s.len() != N * 2 {
        return Err("invalid snapshot size".into());
    }
    let mut out = [0; N];
    for (i, b) in out.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16)?;
    }
    Ok(out)
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::scheduling::{Flow, Profile, Report};
    let mut reports: Vec<Report> = q["reports"]
        .as_array()
        .ok_or("missing reports")?
        .iter()
        .map(bytes)
        .collect::<Result<_, _>>()?;
    let mut s = Flow {
        data: bytes(&q["data"])?,
        pending: serde_json::from_value(q["pending"].clone())?,
        statistics: serde_json::from_value(q["statistics"].clone())?,
        freed: serde_json::from_value(q["freed"].clone())?,
        profile: Profile {
            weight: f64::from_bits(q["weight"].as_u64().ok_or("missing weight")?),
            pressure_threshold: serde_json::from_value(q["threshold"].clone())?,
            triangle_enabled: serde_json::from_value(q["triangle"].clone())?,
        },
    };
    let mut calls = 0;
    let mut missing = false;
    let r = match q["op"].as_str().ok_or("missing op")? {
        "buffers" => {
            s.reset_buffers();
            Ok(Vec::new())
        }
        "mode" => {
            s.reset_mode();
            Ok(Vec::new())
        }
        "angles" => {
            s.reset_angles(q["full"].as_bool().ok_or("missing full")?);
            Ok(Vec::new())
        }
        "push" => {
            let times: Vec<i64> = serde_json::from_value(q["times"].clone())?;
            let incoming: Vec<usize> = serde_json::from_value(q["incoming"].clone())?;
            s.push(
                &mut reports,
                &incoming,
                serde_json::from_value(q["noisy"].clone())?,
                serde_json::from_value(q["bounds"].clone())?,
                || {
                    let n = calls;
                    calls += 1;
                    if let Some(v) = times.get(n) {
                        Ok(*v)
                    } else {
                        missing = true;
                        Err("missing clock".into())
                    }
                },
            )
        }
        _ => return Err("unknown op".into()),
    };
    if missing {
        return Ok(json!({"ok":{"need_clock":calls}}));
    }
    Ok(
        json!({"ok":{"data":hex(&s.data),"pending":s.pending,"freed":s.freed,"statistics":s.statistics,"reports":reports.iter().map(|r|hex(r)).collect::<Vec<_>>(),"clock_calls":calls,"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}}),
    )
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
