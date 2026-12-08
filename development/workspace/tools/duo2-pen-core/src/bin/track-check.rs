use duo2_pen_core::track::{validity, Track};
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
    let mut s = Track {
        data: bytes(&q["data"])?,
        config: bytes(&q["config"])?,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let r = match a["op"].as_str().ok_or("missing op")? {
            "reset" => {
                s.reset();
                json!(null)
            }
            "validity" => json!(validity(&bytes(&a["source"])?)),
            "position" => json!(s.valid_position(serde_json::from_value(a["xy"].clone())?)),
            "transition" => {
                s.transition(
                    &bytes(&a["source"])?,
                    serde_json::from_value(a["signal"].clone())?,
                );
                json!(null)
            }
            "rate" => {
                let mut r = bytes(&a["report"])?;
                s.rate(&mut r);
                json!(hex(&r))
            }
            "update" => {
                let src = bytes(&a["source"])?;
                let mut current = bytes(&a["current"])?;
                let allocation = if a["allocation"].is_null() {
                    None
                } else {
                    Some(bytes(&a["allocation"])?)
                };
                let mut calls = 0;
                let (status, state, report) = s.update(&src, &mut current, || {
                    calls += 1;
                    allocation
                });
                json!({"status":status,"state":state,"report":report.map(|r|hex(&r)),"current":hex(&current),"allocation_calls":calls})
            }
            _ => return Err("unknown operation".into()),
        };
        out.push(json!({"data":hex(&s.data),"result":r}));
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
