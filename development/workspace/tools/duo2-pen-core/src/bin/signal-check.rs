//! JSON differential-test adapter; not the live device interface.
use duo2_pen_core::{
    history::RingHistory,
    signal::{self, Window},
};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn window(v: &Value) -> Result<Window, E> {
    Ok(Window {
        real: serde_json::from_value(v["real"].clone())?,
        imag: serde_json::from_value(v["imag"].clone())?,
        center: serde_json::from_value(v["center"].clone())?,
    })
}
fn words(v: &Value) -> Result<[f32; 18], E> {
    let b: [u32; 18] = serde_json::from_value(v.clone())?;
    Ok(b.map(f32::from_bits))
}
fn run(q: &Value) -> Result<Value, E> {
    Ok(match q["op"].as_str().ok_or("missing op")? {
        "acos" => json!(signal::acos_bits(serde_json::from_value(
            q["word"].clone()
        )?)),
        "peak" => {
            let real: Vec<i16> = serde_json::from_value(q["real"].clone())?;
            let imag: Vec<i16> = serde_json::from_value(q["imag"].clone())?;
            json!(signal::peak(
                &real,
                &imag,
                serde_json::from_value(q["start"].clone())?,
                serde_json::from_value(q["end"].clone())?
            )?)
        }
        "power" => json!(signal::power_window(
            &window(q)?,
            serde_json::from_value(q["roi"].clone())?,
            serde_json::from_value(q["coefficients"].clone())?
        )?),
        "select" => {
            let mut output = words(&q["output"])?;
            let (valid, count) = signal::select_antennas(
                serde_json::from_value(q["maximum"].clone())?,
                &window(q)?,
                &mut output,
                serde_json::from_value(q["count"].clone())?,
            )?;
            json!([valid, count, output.map(f32::to_bits)])
        }
        "phase" => json!(signal::phase_differences(
            &words(&q["values"])?,
            serde_json::from_value(q["count"].clone())?
        )?
        .map(f32::to_bits)),
        "snr" => {
            let rows = q["windows"].as_array().ok_or("missing windows")?;
            if rows.len() != 2 {
                return Err("expected two axes".into());
            }
            let mut windows = [[Window::default(); 16]; 2];
            for (axis, row) in rows.iter().enumerate() {
                let row = row.as_array().ok_or("missing row")?;
                if row.len() != 16 {
                    return Err("expected sixteen windows".into());
                }
                for (i, w) in row.iter().enumerate() {
                    windows[axis][i] = window(w)?;
                }
            }
            json!(signal::snr(
                &windows,
                serde_json::from_value(q["selectors"].clone())?,
                serde_json::from_value(q["maximum"].clone())?,
                serde_json::from_value(q["mode"].clone())?,
                serde_json::from_value(q["secondary"].clone())?,
                serde_json::from_value(q["kind"].clone())?
            )?
            .map(f32::to_bits))
        }
        "history" => {
            let mut h = RingHistory::default();
            let mut states = Vec::new();
            for op in q["actions"].as_array().ok_or("missing actions")? {
                match op[0].as_str().ok_or("missing history action")? {
                    "reset" => h.reset(),
                    "start" => h.start(),
                    "get" => {
                        h.get_history();
                    }
                    "missing" => h.missing_signal(),
                    "set" => h.set_history(
                        f64::from_bits(serde_json::from_value(op[1].clone())?),
                        f64::from_bits(serde_json::from_value(op[2].clone())?),
                    ),
                    _ => return Err("unsupported history action".into()),
                }
                states.push(json!([
                    h.x.to_bits(),
                    h.y.to_bits(),
                    h.remaining,
                    h.recovery,
                    h.force,
                    h.use_history(),
                    h.force_centroids(),
                    h.during_corruption(),
                    h.valid_history()
                ]));
            }
            json!(states)
        }
        _ => return Err("unsupported operation".into()),
    })
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|arg| arg == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(_) => json!({"error":true}),
        };
        writeln!(out, "{result}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
