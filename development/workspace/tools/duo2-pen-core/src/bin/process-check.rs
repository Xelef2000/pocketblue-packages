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
    use duo2_pen_core::process_state::*;
    let v = match q["op"].as_str().ok_or("missing op")? {
        "height" => json!(hover_height(
            get(&q["left"])?,
            get(&q["right"])?,
            get(&q["mode"])?,
            get(&q["high"])?,
            get(&q["low"])?
        )),
        "magnitudes" => {
            let mut result = bytes(&q["result"])?;
            let e = magnitudes(
                &bytes(&q["source"])?,
                &bytes(&q["output"])?,
                &mut result,
                get(&q["address"])?,
                &get::<Vec<u8>>(&q["modes"])?,
            )
            .err();
            json!({"result":hex(&result),"error":e})
        }
        "initialize" => {
            let mut data = bytes(&q["data"])?;
            let mut source = bytes(&q["source"])?;
            let mut output = bytes(&q["output"])?;
            let e = initialize(
                &mut data,
                &mut source,
                &mut output,
                &bytes(&q["cfg"])?,
                get(&q["enabled"])?,
                &get(&q["tables"])?,
                get(&q["counts"])?,
                &get(&q["regions"])?,
                get(&q["address"])?,
            )
            .err();
            json!({"data":hex(&data),"source":hex(&source),"output":hex(&output),"error":e})
        }
        "reset" => {
            let mut data = bytes(&q["data"])?;
            let mut output = bytes(&q["output"])?;
            let e = reset(&mut data, &mut output, get(&q["border"])?).err();
            json!({"data":hex(&data),"output":hex(&output),"error":e})
        }
        _ => return Err("unknown process state op".into()),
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
