//! Offline bundle/framing differential adapter.
use duo2_pen_core::framing;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn main() -> Result<(), E> {
    let path = std::env::args().nth(1).ok_or("descriptor path required")?;
    let l = framing::input_lengths(&std::fs::read(path)?)?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    writeln!(out, "{}", json!(l.to_vec()))?;
    for line in io::stdin().lock().lines() {
        let data: Vec<u8> = serde_json::from_str(&line?)?;
        let result = framing::split(&data, &l).and_then(|parts| {
            parts
                .into_iter()
                .map(|(offset, frame)| {
                    let headers = if matches!(frame[0], 0x0b | 0x0d | 0x1a | 0x3d | 0x3f | 0x4c) {
                        json!(framing::section_headers(framing::pen_payload(frame)?)?)
                    } else {
                        Value::Null
                    };
                    Ok(json!([offset, frame.len(), frame[0], headers]))
                })
                .collect::<Result<Vec<_>, String>>()
        });
        writeln!(
            out,
            "{}",
            match result {
                Ok(v) => json!({"ok":v}),
                Err(_) => json!({"error":true}),
            }
        )?;
    }
    Ok(())
}
