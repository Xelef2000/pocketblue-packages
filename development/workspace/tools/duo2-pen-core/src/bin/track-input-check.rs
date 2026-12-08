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
fn run(q: &Value) -> Result<Value, E> {
    let mut s = duo2_pen_core::track_input::Input {
        data: bytes(&q["data"])?,
        config: bytes(&q["config"])?,
        scaled: q["scaled"].as_bool().ok_or("missing scaled")?,
        display: bytes(&q["display"])?,
        offsets: serde_json::from_value::<[u32; 2]>(q["offsets"].clone())?.map(f32::from_bits),
        split: bytes(&q["split"])?,
    };
    if q["op"] == "flow" {
        let mut current = bytes(&q["current"])?;
        let mut prepared = bytes(&q["prepared"])?;
        let allocation = if q["allocation"].is_null() {
            None
        } else {
            Some(bytes(&q["allocation"])?)
        };
        let alias: Option<usize> = serde_json::from_value(q["report_alias"].clone())?;
        let pool_alias: Option<usize> = serde_json::from_value(q["pool_alias"].clone())?;
        let next: u64 = serde_json::from_value(q["next"].clone())?;
        if pool_alias.is_some_and(|v| v > 0x1708 - 12) {
            return Err("pool alias outside state".into());
        }
        let mut calls = 0;
        let result = duo2_pen_core::track_input::run(
            &mut s,
            bytes(&q["track_config"])?,
            &bytes(&q["source"])?,
            &bytes(&q["zero"])?,
            &mut current,
            &mut prepared,
            |data| {
                calls += 1;
                if let Some(offset) = pool_alias {
                    if allocation.is_some() {
                        data[offset..offset + 8].copy_from_slice(&next.to_le_bytes());
                    } else {
                        let n =
                            u32::from_le_bytes(data[offset + 8..offset + 12].try_into().unwrap());
                        data[offset + 8..offset + 12]
                            .copy_from_slice(&n.wrapping_add(1).to_le_bytes());
                    }
                }
                allocation.map(|report| duo2_pen_core::track_input::Allocation { report, alias })
            },
        );
        let (status, category, report, error) = match result {
            Ok((a, b, c)) => (Some(a), b, c, None),
            Err(e) => (None, None, None, Some(e)),
        };
        return Ok(
            json!({"ok":{"data":hex(&s.data),"current":hex(&current),"prepared":hex(&prepared),"status":status,"category":category,"report":report.as_ref().map(|v|hex(v)),"allocation_calls":calls,"error":error}}),
        );
    }
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let r = match a["op"].as_str().ok_or("missing op")? {
            "translate" => s
                .translate(
                    serde_json::from_value(a["xy"].clone())?,
                    a["relative"].as_bool().ok_or("missing relative")?,
                )
                .map(|r| json!(r)),
            "prepare" => s
                .prepare(&bytes(&a["source"])?, &bytes(&a["zero"])?)
                .map(|r| json!(hex(&r))),
            "finish" => {
                s.finish(&bytes(&a["source"])?);
                Ok(json!(null))
            }
            _ => return Err("unknown op".into()),
        };
        out.push(json!({"data":hex(&s.data),"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}));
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
