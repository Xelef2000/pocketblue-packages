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
    use duo2_pen_core::{history::RingHistory, reset};
    let v = match q["op"].as_str().ok_or("missing op")? {
        "digital" => {
            let mut d = bytes(&q["data"])?;
            reset::digital(&mut d);
            json!(hex(&d))
        }
        "zero" => {
            let mut d = bytes(&q["data"])?;
            reset::zero(&mut d);
            json!(hex(&d))
        }
        "border" => {
            let mut d = bytes(&q["data"])?;
            reset::border(&mut d);
            json!(hex(&d))
        }
        "smoothing" => {
            let mut d = bytes(&q["data"])?;
            reset::smoothing(&mut d);
            json!(hex(&d))
        }
        "matrices" => json!(reset::initial_matrices()
            .into_iter()
            .map(|(o, r, c, v)| (o, r, c, v.into_iter().map(f64::to_bits).collect::<Vec<_>>()))
            .collect::<Vec<_>>()),
        "alternate" => {
            let m: [u32; 2] = get(&q["methods"])?;
            json!(m.iter().any(|v| [6, 7].contains(v)))
        }
        "history" => {
            let mut s = RingHistory {
                x: f64::from_bits(get(&q["x"])?),
                y: f64::from_bits(get(&q["y"])?),
                remaining: get(&q["remaining"])?,
                recovery: get(&q["recovery"])?,
                force: get(&q["force"])?,
            };
            let mut out = Vec::new();
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let result = match a["op"].as_str().ok_or("missing history op")? {
                    "reset" => {
                        s.reset();
                        Value::Null
                    }
                    "start" => {
                        s.start();
                        Value::Null
                    }
                    "missing" => {
                        s.missing_signal();
                        Value::Null
                    }
                    "get" => json!(s.get_history().map(f64::to_bits)),
                    "set" => {
                        s.set_history(f64::from_bits(get(&a["x"])?), f64::from_bits(get(&a["y"])?));
                        Value::Null
                    }
                    "use" => json!(s.use_history()),
                    "force" => json!(s.force_centroids()),
                    "during" => json!(s.during_corruption()),
                    "valid" => json!(s.valid_history()),
                    _ => return Err("unknown history operation".into()),
                };
                out.push(json!({"x":s.x.to_bits(),"y":s.y.to_bits(),"remaining":s.remaining,"recovery":s.recovery,"force":s.force,"result":result}));
            }
            json!(out)
        }
        _ => return Err("unknown retained operation".into()),
    };
    Ok(json!({"ok":v}))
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
