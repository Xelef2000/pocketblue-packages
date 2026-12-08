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
    let mut state = duo2_pen_core::identity::Identity {
        manager: bytes(&q["manager"])?,
        history: bytes(&q["history"])?,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let result: Result<Value, String> = match a["op"].as_str().ok_or("missing op")? {
            "cycle" => {
                state.cycle(get(&a["value"])?);
                Ok(Value::Null)
            }
            "local" => {
                state.local(get(&a["value"])?);
                Ok(Value::Null)
            }
            "reset" => {
                state.reset_protocol();
                Ok(Value::Null)
            }
            "lookup" => state.lookup(get(&a["value"])?).map(|v| json!(v)),
            "filter" => state
                .filter(get(&a["value"])?, get(&a["pending"])?)
                .map(|()| Value::Null),
            "update" => state.update(get(&a["value"])?).map(|()| Value::Null),
            "finalize" => state.finalize().map(|()| Value::Null),
            _ => return Err("unknown identity operation".into()),
        };
        out.push(json!({"manager":hex(&state.manager),"history":hex(&state.history),"result":result.as_ref().ok(),"error":result.err()}));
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
