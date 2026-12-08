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
    use duo2_pen_core::power_assembly::*;
    let mut state = bytes(&q["state"])?;
    let mut output = bytes(&q["output"])?;
    let source = bytes(&q["source"])?;
    let words: [[u32; 2]; 2] = get(&q["coefficients"])?;
    let coefficients = words.map(|p| p.map(f32::from_bits));
    let (value, error) = if q["op"] == "common" {
        match common(
            &mut state,
            &mut output,
            &source,
            get(&q["hover"])?,
            coefficients,
        ) {
            Ok(()) => (None, None),
            Err(e) => (None, Some(e)),
        }
    } else {
        match assemble(
            &mut state,
            &mut output,
            &source,
            &bytes(&q["raw"])?,
            get(&q["hover"])?,
            get(&q["ring"])?,
            coefficients,
        ) {
            Ok(v) => (Some(u32::from(v)), None),
            Err(e) => (None, Some(e)),
        }
    };
    Ok(json!({"ok":{"state":hex(&state),"output":hex(&output),"value":value,"error":error}}))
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
