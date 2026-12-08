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
    let mut s = duo2_pen_core::z_distance::Distance {
        data: bytes(&q["data"])?,
        config: bytes(&q["config"])?,
        decay: f64::from_bits(get(&q["decay"])?),
        gain: f64::from_bits(get(&q["gain"])?),
        average_update: None,
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let mut stats = bytes(&a["stats"])?;
        let r = match a["op"].as_str().ok_or("missing op")? {
            "reset" => {
                s.reset();
                Ok(())
            }
            "pen" => {
                s.reset_pen();
                Ok(())
            }
            "add" => s.add(f32::from_bits(get(&a["value"])?)),
            "counters" => s.counters(f32::from_bits(get(&a["value"])?), &mut stats),
            "inking" => s.inking(f32::from_bits(get(&a["value"])?)),
            "uplink" => {
                s.uplink();
                Ok(())
            }
            "handle" => s.handle(
                get(&a["valid"])?,
                f32::from_bits(get(&a["value"])?),
                get(&a["mode"])?,
                get(&a["physical"])?,
                &mut stats,
            ),
            _ => return Err("unknown op".into()),
        };
        out.push(json!({"data":hex(&s.data),"stats":hex(&stats),"average":s.average_update.map(f32::to_bits),"error":r.is_err()}));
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
