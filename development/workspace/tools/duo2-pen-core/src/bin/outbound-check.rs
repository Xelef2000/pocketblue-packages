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
    let mut s = duo2_pen_core::outbound::Manager {
        data: bytes(&q["data"])?,
        config: bytes(&q["config"])?,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let objects: Vec<duo2_pen_core::outbound::Report> = a["objects"]
            .as_array()
            .ok_or("missing objects")?
            .iter()
            .map(bytes)
            .collect::<Result<_, _>>()?;
        let reports: Vec<usize> = serde_json::from_value(a["reports"].clone())?;
        let pending: Vec<usize> = serde_json::from_value(a["pending"].clone())?;
        let r = s.update(
            bytes(&a["output"])?,
            &objects,
            &reports,
            &pending,
            &bytes(&a["current"])?,
            a["enabled"].as_bool().ok_or("missing enabled")?,
        );
        out.push(json!({"data":hex(&s.data),"result":match r{Ok((output,freed))=>json!({"ok":{"output":hex(&output),"freed":freed}}),Err(_)=>json!({"error":true})}}));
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
