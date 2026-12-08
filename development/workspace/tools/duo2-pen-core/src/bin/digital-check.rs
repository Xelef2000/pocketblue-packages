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
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::digital::*;
    if q["kind"] == "post" {
        let mut state = DigitalPost {
            data: bytes(&q["data"])?,
            mappings: get(&q["mappings"])?,
            thresholds: get(&q["thresholds"])?,
        };
        let mut out = Vec::new();
        for a in q["actions"].as_array().ok_or("missing actions")? {
            let error = state.update(&bytes(&a["source"])?).err();
            out.push(json!({"data":hex(&state.data),"error":error}));
        }
        return Ok(json!({"ok":out}));
    }
    let mut state = Hasta {
        data: bytes(&q["data"])?,
        thresholds: get(&q["thresholds"])?,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let mut output = bytes(&a["output"])?;
        let error = match a["op"].as_str().ok_or("missing op")? {
            "none" => state.no_detection(&mut output).err(),
            "run" => state
                .run(
                    &mut output,
                    &get::<Vec<u8>>(&a["bits"])?,
                    &get::<Vec<i32>>(&a["powers"])?,
                    get(&a["count"])?,
                    get(&a["mode"])?,
                    get(&a["valid"])?,
                    get(&a["cycle"])?,
                )
                .err(),
            _ => return Err("unknown digital op".into()),
        };
        out.push(json!({"data":hex(&state.data),"output":hex(&output),"error":error}));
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
