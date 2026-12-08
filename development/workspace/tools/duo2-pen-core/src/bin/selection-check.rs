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
    use duo2_pen_core::selection::*;
    let v = match q["op"].as_str().ok_or("missing op")? {
        "samples" => {
            let v = samples(
                get(&q["antenna"])?,
                get(&q["lower"])?,
                get(&q["upper"])?,
                get(&q["tip"])?,
                get(&q["ring"])?,
            );
            json!({"low":v.low,"high":v.high,"offset":v.offset,"tip":v.tip,"cross_tip":v.cross_tip,"ring":v.ring,"far_ring":v.far_ring})
        }
        "refresh" => json!(refresh(
            get(&q["antenna"])?,
            get(&q["lower"])?,
            get(&q["upper"])?,
            get(&q["method"])?
        )?),
        "area" | "edge" => {
            let regions: Vec<[u8; 4]> = get(&q["regions"])?;
            let lookup: Vec<u8> = get(&q["lookup"])?;
            let t = Topology {
                regions: &regions,
                lookup: &lookup,
                stitched: get(&q["stitched"])?,
                flip: get(&q["flip"])?,
                swap: get(&q["swap"])?,
            };
            if q["op"] == "area" {
                json!(t.area(get(&q["current"])?, get(&q["reference"])?)?)
            } else {
                json!(t.edge_model(get(&q["current"])?, get(&q["reference"])?)?)
            }
        }
        "amplitude" => {
            let mut data = bytes(&q["data"])?;
            let profile: Vec<u8> = get(&q["profile"])?;
            let config: Vec<u8> = get(&q["config"])?;
            let result = amplitude(
                &mut data,
                &profile,
                &config,
                get(&q["axis"])?,
                get(&q["bins"])?,
                get(&q["flags"])?,
                get(&q["vendor"])?,
                get(&q["stitched"])?,
            )?;
            json!({"result":result,"data":hex(&data)})
        }
        _ => return Err("unknown selection operation".into()),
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
