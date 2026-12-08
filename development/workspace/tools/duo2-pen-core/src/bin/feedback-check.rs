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
    use duo2_pen_core::feedback::*;
    let mut data = bytes(&q["data"])?;
    let error = match q["op"].as_str().ok_or("missing op")? {
        "initialize" => {
            let mut initialized = get(&q["initialized"])?;
            let error = initialize(&mut data, &mut initialized, get(&q["address"])?).err();
            return Ok(json!({"ok":{"data":hex(&data),"initialized":initialized,"error":error}}));
        }
        "eligible" => {
            return Ok(json!({"ok":eligible(&bytes(&q["manager"])?,&data,get(&q["source"])?)}))
        }
        "payload" => {
            let mut manager = bytes(&q["manager"])?;
            let (out, extra) = payload(&mut manager, &bytes(&q["source"])?, &bytes(&q["history"])?);
            return Ok(
                json!({"ok":{"manager":hex(&manager),"payload":hex(&out),"extra":hex(&extra)}}),
            );
        }
        "debug" => {
            let mut previous = get(&q["previous"])?;
            let error = debug_identity(&mut data, &mut previous, get(&q["identity"])?).err();
            return Ok(json!({"ok":{"data":hex(&data),"previous":previous,"error":error}}));
        }
        "store" => store(
            &mut data,
            &bytes(&q["payload"])?,
            &bytes(&q["extra"])?,
            &Config {
                manager_initialized: get(&q["manager_initialized"])?,
                configuration_initialized: get(&q["configuration_initialized"])?,
                manager_bytes: get(&q["manager_bytes"])?,
                flag: get(&q["flag"])?,
            },
        )
        .err(),
        _ => return Err("unsupported feedback operation".into()),
    };
    Ok(json!({"ok":{"data":hex(&data),"error":error}}))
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
