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
    use duo2_pen_core::beacon_transfer::*;
    let value = match q["op"].as_str().ok_or("missing operation")? {
        "black" => {
            let mut out = bytes(&q["out"])?;
            black_input(&bytes(&q["source"])?, &mut out);
            json!({"out":hex(&out)})
        }
        "position" => {
            let mut out = bytes(&q["out"])?;
            position_input(
                &bytes(&q["source"])?,
                &mut out,
                get(&q["vendor"])?,
                get(&q["voltage"])?,
            );
            json!({"out":hex(&out)})
        }
        "noise" => {
            let mut out = bytes(&q["out"])?;
            let antennas: Vec<u8> = get(&q["antennas"])?;
            let error = noise(
                &bytes(&q["source"])?,
                &mut out,
                &bytes(&q["raw"])?,
                &antennas,
                get(&q["thresholds"])?,
            )
            .err();
            json!({"out":hex(&out),"error":error})
        }
        "vendor" => {
            let table: Vec<u64> = get(&q["table"])?;
            let cached = if q["cached"].is_null() {
                None
            } else {
                Some(VendorEntry {
                    token: get(&q["cached"][0])?,
                    vendor: get(&q["cached"][1])?,
                })
            };
            let (token, updated) = vendor_entry(
                cached.as_ref(),
                table.as_slice().try_into()?,
                get(&q["vendor"])?,
            );
            json!({"token":token,"updated":updated})
        }
        "voltage" => {
            let data: Vec<u8> = get(&q["data"])?;
            json!({"voltage":last_voltage(&data)?})
        }
        _ => return Err("unknown beacon operation".into()),
    };
    Ok(json!({"ok":value}))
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
