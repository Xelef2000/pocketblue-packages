use duo2_touch_core::{metadata::Metadata, packet};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn main() {
    let mut state = Metadata::default();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let result = if q["reset"] == true {
            state = Metadata::default();
            json!({"reset":true})
        } else {
            let hex = q["hex"].as_str().unwrap();
            let bytes: Vec<u8> = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
                .collect();
            let input = state.push(&packet::decode(&bytes).unwrap()).unwrap();
            let before = input.as_ref().map(|(_, g)| g.to_vec());
            if let Some((input, _)) = input {
                state.finish(input.region, q["event"] == true).unwrap();
            }
            json!({"before":before,"general":state.general.iter().map(|g|g.to_vec()).collect::<Vec<_>>(),"previous_sequence":state.previous_sequence})
        };
        writeln!(out, "{result}").unwrap();
        out.flush().unwrap();
    }
}
