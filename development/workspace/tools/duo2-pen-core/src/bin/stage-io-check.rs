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
    use duo2_pen_core::stage_io::*;
    let v = match q["op"].as_str().ok_or("missing op")? {
        "beacon_prepare" => {
            let mut result = bytes(&q["result"])?;
            let e = prepare_beacon(
                &bytes(&q["data"])?,
                &bytes(&q["source"])?,
                &bytes(&q["process"])?,
                &mut result,
                get(&q["region"])?,
                get(&q["object_address"])?,
                get(&q["address"])?,
            )
            .err();
            json!({"result":hex(&result),"error":e})
        }
        "beacon_handle" => {
            let mut data = bytes(&q["data"])?;
            let mut process = bytes(&q["process"])?;
            handle_beacon(&mut data, &mut process, &bytes(&q["result"])?);
            json!({"data":hex(&data),"process":hex(&process)})
        }
        "beacon_copy" => {
            let mut result = bytes(&q["result"])?;
            copy_beacon(&bytes(&q["source"])?, &mut result);
            json!(hex(&result))
        }
        "pressure_prepare" => {
            let mut result = bytes(&q["result"])?;
            let e = prepare_pressure(
                &bytes(&q["data"])?,
                &bytes(&q["process"])?,
                &bytes(&q["digital"])?,
                &bytes(&q["source"])?,
                &mut result,
                get(&q["region"])?,
                get(&q["address"])?,
            )
            .err();
            json!({"result":hex(&result),"error":e})
        }
        "pressure_handle" => {
            let mut data = bytes(&q["data"])?;
            let mut process = bytes(&q["process"])?;
            let mut result = bytes(&q["result"])?;
            handle_pressure(&mut data, &mut process, &mut result);
            json!({"data":hex(&data),"process":hex(&process),"result":hex(&result)})
        }
        "puc" => {
            let mut data = bytes(&q["data"])?;
            let mut source = bytes(&q["source"])?;
            puc(&mut data, &mut source, get(&q["preserve"])?);
            json!({"data":hex(&data),"source":hex(&source)})
        }
        _ => return Err("unknown stage IO operation".into()),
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
