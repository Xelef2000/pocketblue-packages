//! Offline shared-ID routing regression checker; no device access.
use duo2_pen_core::framing;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let hex: String = serde_json::from_str(&line?)?;
        if !hex.is_ascii() || !hex.len().is_multiple_of(2) {
            return Err("invalid hex".into());
        }
        let frame = (0..hex.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&hex[i..i + 2], 16))
            .collect::<Result<Vec<_>, _>>()?;
        let result = if framing::is_heat_touch(&frame) {
            json!({"route":"touch"})
        } else {
            match framing::pen_payload(&frame) {
                Ok(p) => json!({"route":"pen","sha256":format!("{:x}",Sha256::digest(p))}),
                Err(_) => json!({"route":"error"}),
            }
        };
        writeln!(out, "{result}")?;
    }
    Ok(())
}
#[cfg(test)]
#[test]
fn regression_on_target_architecture() {
    assert!(framing::is_heat_touch(include_bytes!(
        "../../tests/fixtures/shared-id-touch.bin"
    )));
}
