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
    use duo2_pen_core::signal_clean::*;
    let mut aux = bytes(&q["aux"])?;
    let regions: Vec<[u8; 2]> = get(&q["regions"])?;
    let antenna_regions: Vec<u8> = get(&q["antenna_regions"])?;
    let topology = Topology {
        bounds: get(&q["bounds"])?,
        stitched: get(&q["stitched"])?,
        regions: &regions,
        antenna_regions: &antenna_regions,
    };
    if q["op"] == "flow" {
        let source = bytes(&q["source"])?;
        let mut enabled = get(&q["enabled"])?;
        let cfg = FlowConfig {
            topology,
            flip_axes: get(&q["flip_axes"])?,
            swap_axes: get(&q["swap_axes"])?,
            force_tip: get(&q["force_tip"])?,
            ring: get(&q["ring"])?,
        };
        let (value, error) = match flow(&mut aux, &source, get(&q["peaks"])?, &mut enabled, &cfg) {
            Ok(v) => (Some(v), None),
            Err(e) => (None, Some(e)),
        };
        return Ok(json!({"ok":{"aux":hex(&aux),"enabled":enabled,"value":value,"error":error}}));
    }
    let request = Request {
        axis: get(&q["axis"])?,
        transmitter: get(&q["transmitter"])?,
        selector: get(&q["selector"])?,
        center: get(&q["center"])?,
        radius: get(&q["radius"])?,
        background: get(&q["background"])?,
        auxiliary: get(&q["auxiliary"])?,
    };
    let (value, error) = match duo2_pen_core::signal_clean::run(&mut aux, &topology, &request) {
        Ok(v) => (v, None),
        Err(e) => (None, Some(e)),
    };
    Ok(json!({"ok":{"aux":hex(&aux),"value":value,"error":error}}))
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
