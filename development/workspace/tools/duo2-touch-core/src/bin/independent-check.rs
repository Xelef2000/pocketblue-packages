#[path = "support/shadow_profile.rs"]
mod profile;
use duo2_touch_core::{independent::Independent, packet};
use serde_json::{json, Value};
use std::{
    io::{self, BufRead, Write},
    path::Path,
};
fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut p = Independent::new([
        profile::load(Path::new(&args[1])).unwrap(),
        profile::load(Path::new(&args[1])).unwrap(),
    ])
    .unwrap();
    let geometry = duo2_touch_core::linux_touch::Geometry::from_tracker(
        &p.engines[0].profile.post.reports,
        [1343, 1891],
    )
    .unwrap();
    let mut encoders: [duo2_touch_core::linux_touch::Encoder; 2] = Default::default();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let s = q["hex"].as_str().unwrap();
        let raw: Vec<_> = (0..s.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
            .collect();
        let packet = packet::decode(&raw).unwrap();
        let result = p.push(&packet).unwrap();
        if let Some((region, frame)) = &result {
            let contacts = geometry.contacts(frame).unwrap();
            assert!(contacts.iter().all(|c| c.panel == 1 - region));
            encoders[*region].update(&contacts).unwrap();
        }
        writeln!(out,"{}",match result{Some((region,r))=>json!({"region":region,"reports":r.iter().map(|b|format!("{b:02x}")).collect::<String>()}),None=>json!(null)}).unwrap();
        out.flush().unwrap();
    }
}
