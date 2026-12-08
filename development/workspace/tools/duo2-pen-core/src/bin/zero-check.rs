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
    if q["op"].as_str() == Some("prepare") {
        return Ok(
            json!({"ok":hex(&duo2_pen_core::zero_force::prepare(&bytes(&q["source"])?,get(&q["enabled"]) ?))}),
        );
    }
    use duo2_pen_core::{entry::History, pressure::Curve, z_distance::Distance, zero_force::Post};
    let data: [u8; 0x2f8] = bytes(&q["data"])?;
    let coefficients = get::<[[u32; 5]; 2]>(&q["coefficients"])?.map(|r| r.map(f32::from_bits));
    let curve = Curve {
        mode: get(&q["curve"][0])?,
        coefficients: get(&q["curve"][1])?,
    };
    let mut s = Post {
        data,
        config: bytes(&q["config"])?,
        curve,
        coefficients,
        histories: get(&q["histories"])?,
        distance: Distance {
            data: data[0x100..0x2f0].try_into()?,
            config: bytes(&q["distance_config"])?,
            decay: f64::from_bits(get(&q["decay"])?),
            gain: f64::from_bits(get(&q["gain"])?),
            average_update: None,
        },
        entries: History::from_snapshot(data[0x98..0xe8].try_into()?)?,
        exit_factor: f64::from_bits(get(&q["exit_factor"])?),
        voltage_update: None,
        stats: [0; 0x46],
    };
    let mut out = Vec::new();
    for a in q["actions"].as_array().ok_or("missing actions")? {
        let r = s.update(&bytes(a)?);
        out.push(json!({"data":hex(&s.data),"distance":hex(&s.distance.data),"entries":hex(&s.entries.snapshot()),"histories":s.histories,"voltage":s.voltage_update.map(f32::to_bits),"average":s.distance.average_update.map(f32::to_bits),"result":match r{Ok(v)=>json!({"ok":hex(&v)}),Err(_)=>json!({"error":true})}}));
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
