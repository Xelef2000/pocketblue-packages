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
    use duo2_pen_core::manager_window::*;
    if q["op"] == "tracking" {
        let mut manager = bytes(&q["manager"])?;
        retain_tracking(&mut manager, &bytes(&q["source"])?, get(&q["enabled"])?);
        return Ok(json!({"ok":hex(&manager)}));
    }
    let table: Vec<[u8; 8]> = get(&q["table"])?;
    let table: [_; 49] = table.try_into().map_err(|_| "invalid vendor table")?;
    let vendor = get(&q["vendor"])?;
    let calculation = vendor_calculation(vendor, &table);
    let mut state = WindowState {
        manager: bytes(&q["manager"])?,
        feedback: bytes(&q["feedback"])?,
        feedback_initialized: get(&q["initialized"])?,
        feedback_address: get(&q["feedback_address"])?,
    };
    let mut source = bytes(&q["source"])?;
    let error = state
        .prepare(
            &mut source,
            get(&q["unsigned"])?,
            get(&q["relative"])?,
            vendor,
            calculation,
        )
        .err();
    Ok(
        json!({"ok":{"manager":hex(&state.manager),"feedback":hex(&state.feedback),"initialized":state.feedback_initialized,"source":hex(&source),"error":error}}),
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
