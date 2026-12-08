#[path = "support/tracker_profile.rs"]
mod loader;
use duo2_touch_core::{tracker_motion, tracker_store::Store};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn bytes(v: &Value) -> Vec<u8> {
    let s = v.as_str().unwrap();
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let update = &root["profile"]["updates"][0];
    let mut motion = loader::motion(&update["motion"]);
    let kalman = loader::kalman(&update["kalman"]);
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let mut store = Store::default();
        store.records[0] = bytes(&q["record"]).try_into().unwrap();
        motion.reported.noise = q["noise"].as_u64().unwrap() as u8;
        motion.reported.previous_source = q["previous_source"].as_u64().unwrap() as u8;
        motion.size_weight = 0.3;
        motion.size_smoothing = q["smoothing"].as_u64().unwrap() as u8;
        let interval = q["interval"].as_f64().unwrap() as f32;
        let (incoming, delta, error) = tracker_motion::prefix(
            &mut store,
            0,
            &bytes(&q["report"]).try_into().unwrap(),
            &motion,
            interval,
        )
        .unwrap();
        let snrs: Vec<u16> = q["snrs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as u16)
            .collect();
        let indexes = tracker_motion::kalman(
            &mut store,
            0,
            &kalman,
            interval,
            q["source"].as_u64().unwrap() as u8,
            &[],
            &snrs,
            0,
        )
        .unwrap();
        writeln!(out,"{}",json!({"record":store.records[0].iter().map(|b|format!("{b:02x}")).collect::<String>(),"incoming":incoming.iter().map(|b|format!("{b:02x}")).collect::<String>(),"delta":delta.to_bits(),"error":error.to_bits(),"indexes":indexes})).unwrap();
        out.flush().unwrap();
    }
}
