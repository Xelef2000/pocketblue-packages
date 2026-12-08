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
    use duo2_pen_core::manager_report::*;
    if q["op"] == "update" {
        let mut manager = bytes(&q["manager"])?;
        let mut previous = get(&q["previous"])?;
        let cfg = ReportConfig {
            pi: f64::from_bits(get(&q["pi"])?),
            axis_order: get(&q["axis_order"])?,
            flip: get(&q["flip"])?,
            swap: get(&q["swap"])?,
            dimensions: get(&q["dimensions"])?,
        };
        let routing = Routing {
            enabled: get(&q["enabled"])?,
            gap: get(&q["gap"])?,
            boundary_width: get(&q["width"])?,
            left: get(&q["left"])?,
            fold: get(&q["fold"])?,
            relative: get(&q["relative"])?,
        };
        let error = update(
            &mut manager,
            &mut previous,
            &cfg,
            &routing,
            get(&q["identity"])?,
        )
        .err();
        return Ok(json!({"ok":{"manager":hex(&manager),"previous":previous,"error":error}}));
    }
    if q["op"] == "route" {
        let mut output = bytes(&q["output"])?;
        let routing = Routing {
            enabled: get(&q["enabled"])?,
            gap: get(&q["gap"])?,
            boundary_width: get(&q["width"])?,
            left: get(&q["left"])?,
            fold: get(&q["fold"])?,
            relative: get(&q["relative"])?,
        };
        let region = routing.route(&mut output);
        return Ok(json!({"ok":{"output":hex(&output),"region":region}}));
    }
    let mut source = bytes(&q["source"])?;
    let mut output = bytes(&q["output"])?;
    let mut previous = get(&q["previous"])?;
    let cfg = ReportConfig {
        pi: f64::from_bits(get(&q["pi"])?),
        axis_order: get(&q["axis_order"])?,
        flip: get(&q["flip"])?,
        swap: get(&q["swap"])?,
        dimensions: get(&q["dimensions"])?,
    };
    let error = prepare(
        &mut source,
        &mut output,
        get(&q["timestamp"])?,
        get(&q["transform"])?,
        &mut previous,
        &cfg,
    )
    .err();
    Ok(
        json!({"ok":{"source":hex(&source),"output":hex(&output),"previous":previous,"error":error}}),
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
