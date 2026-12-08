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
struct Provider {
    events: Vec<Value>,
    used: usize,
    allowed: bool,
    need: Option<Value>,
}
impl Provider {
    fn event(&mut self, kind: &str, seed: Option<u32>) -> Result<Value, String> {
        let Some(event) = self.events.get(self.used) else {
            self.need = Some(json!({"kind":kind,"seed":seed}));
            return Err("missing provider event".into());
        };
        if event["kind"] != kind || seed.is_some() && event["seed"] != json!(seed) {
            return Err("provider event order mismatch".into());
        }
        self.used += 1;
        Ok(event.clone())
    }
}
impl duo2_pen_core::recent::Providers for Provider {
    fn time(&mut self) -> Result<i64, String> {
        self.event("time", None)?["value"]
            .as_i64()
            .ok_or("invalid clock value".into())
    }
    fn random_available(&self) -> bool {
        self.allowed
    }
    fn seed(&mut self, value: u32) -> Result<(), String> {
        self.event("seed", Some(value))?;
        Ok(())
    }
    fn random(&mut self) -> Result<i32, String> {
        let v = self.event("random", None)?["value"]
            .as_i64()
            .ok_or("invalid random value")?;
        i32::try_from(v).map_err(|_| "random outside signed32".into())
    }
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::recent::*;
    let table: Vec<[u8; 8]> = get(&q["table"])?;
    let mut state = Recent {
        data: bytes(&q["data"])?,
        table: table.try_into().map_err(|_| "invalid vendor table")?,
        random_initialized: get(&q["initialized"])?,
    };
    let mut p = Provider {
        events: get(&q["events"])?,
        used: 0,
        allowed: get(&q["random_allowed"])?,
        need: None,
    };
    let a = &q["action"];
    let result: Result<Value, String> = match a["op"].as_str().ok_or("missing op")? {
        "vendor" => Ok(json!(state.vendor(get(&a["identity"])?))),
        "kind" => {
            state.kind(get(&a["vendor"])?, get(&a["kind"])?);
            Ok(Value::Null)
        }
        "assign" => state
            .assign(get(&a["enable"])?, &mut p)
            .map(|()| Value::Null),
        "update" => state
            .update(get(&a["identity"])?, get(&a["protocol"])?, &mut p)
            .map(|()| Value::Null),
        _ => return Err("unknown recent operation".into()),
    };
    if let Some(need) = p.need {
        return Ok(json!({"need":need}));
    }
    Ok(
        json!({"ok":{"data":hex(&state.data),"initialized":state.random_initialized,"events_used":p.used,"result":result.as_ref().ok(),"error":result.err()}}),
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
