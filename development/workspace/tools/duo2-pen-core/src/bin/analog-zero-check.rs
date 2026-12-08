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
    use duo2_pen_core::analog_zero::*;
    if q["op"] == "proximity" {
        let words: [u32; 14] = get(&q["values"])?;
        return Ok(
            json!({"ok":proximity(words.map(f32::from_bits),&bytes(&q["config"])?).to_bits()}),
        );
    }
    if q["op"] == "voltage" {
        let words: Vec<u32> = get(&q["signals"])?;
        let words: [u32; 36] = words.try_into().map_err(|_| "invalid signal count")?;
        let weights: Vec<u32> = get(&q["weights"])?;
        let weights: [u32; 182] = weights.try_into().map_err(|_| "invalid voltage weights")?;
        return Ok(
            json!({"ok":voltage(words.map(f32::from_bits),get(&q["offsets"])?,weights.map(f32::from_bits)).to_bits()}),
        );
    }
    let mut history = History {
        last: get(&q["last"])?,
        values: get::<[u32; 4]>(&q["history"])?.map(f32::from_bits),
    };
    if q["op"] == "distance" {
        let words: Vec<u32> = get(&q["signals"])?;
        let words: [u32; 36] = words.try_into().map_err(|_| "invalid signal count")?;
        let value = distance(
            words.map(f32::from_bits),
            get(&q["offsets"])?,
            &bytes(&q["config"])?,
            f32::from_bits(get(&q["voltage"])?),
            get(&q["valid"])?,
            get(&q["cycle"])?,
            &mut history,
        );
        return Ok(
            json!({"ok":{"value":value.map(f32::to_bits),"last":history.last,"history":history.values.map(f32::to_bits)}}),
        );
    }
    let mut state = bytes(&q["state"])?;
    let source = bytes(&q["source"])?;
    let profile = bytes(&q["profile"])?;
    if q["op"] == "prepare" || q["op"] == "borders" {
        let mut enabled = get(&q["enabled"])?;
        let result = if q["op"] == "prepare" {
            Some(prepare(
                &mut state,
                &source,
                &profile,
                f32::from_bits(get(&q["gain"])?),
                &mut enabled,
            ))
        } else {
            borders(&mut state, &source, &profile, &mut enabled);
            None
        };
        return Ok(json!({"ok":{"state":hex(&state),"enabled":enabled,"result":result}}));
    }
    let mut out = bytes(&q["out"])?;
    let error = duo2_pen_core::analog_zero::run(
        &mut state,
        &source,
        &mut out,
        &mut history,
        &FlowConfig {
            profile: &profile,
            gain: f32::from_bits(get(&q["gain"])?),
            vendor: get(&q["vendor"])?,
            output_token: get(&q["output_token"])?,
        },
    )
    .err();
    Ok(
        json!({"ok":{"state":hex(&state),"out":hex(&out),"last":history.last,"history":history.values.map(f32::to_bits),"error":error}}),
    )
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
