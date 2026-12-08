//! Offline differential harness; never opens a device.
use duo2_touch_core::segmentation::{segment, Profile};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn floats(v: &Value) -> Vec<f32> {
    v.as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_f64().unwrap() as f32)
        .collect()
}
fn main() {
    let profile: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).expect("profile")).unwrap())
            .unwrap();
    let v = &profile["profile"]["segmentation"];
    let f = |k: &str| v[k].as_f64().unwrap() as f32;
    let u = |k: &str| v[k].as_u64().unwrap() as usize;
    let mut p = Profile {
        levels: v["levels"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| (v[0].as_f64().unwrap() as f32, v[1].as_u64().unwrap() as u32))
            .collect(),
        lower: f("lower"),
        upper: f("upper"),
        signals: floats(&v["signals"]).try_into().unwrap(),
        junction_threshold: f("junction_threshold"),
        eligibility_threshold: f("eligibility_threshold"),
        pixel_limit: u("pixel_limit") as u32,
        encoding_offset: f("encoding_offset"),
        encoding_step: f("encoding_step"),
        moment_step: f("moment_step"),
        moment_floor: f("moment_floor"),
        vectors: std::array::from_fn(|i| {
            std::array::from_fn(|j| v["vectors"][i][j].as_i64().unwrap() as i32)
        }),
        blob_limit: u("blob_limit"),
        pair_capacity: u("pair_capacity"),
    };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let heat: Vec<u8> = q["heat"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as u8)
            .collect();
        p.blob_limit = q["blob_limit"]
            .as_u64()
            .map(|v| v as usize)
            .unwrap_or(u("blob_limit"));
        p.pair_capacity = q["pair_capacity"]
            .as_u64()
            .map(|v| v as usize)
            .unwrap_or(u("pair_capacity"));
        p.pixel_limit = q["pixel_limit"]
            .as_u64()
            .map(|v| v as u32)
            .unwrap_or(u("pixel_limit") as u32);
        let result = match segment(
            &heat,
            q["width"].as_u64().unwrap() as usize,
            q["height"].as_u64().unwrap() as usize,
            q["noise"].as_u64().unwrap() as u32,
            &p,
        ) {
            Err(e) => json!({"error":e}),
            Ok(s) => {
                json!({"status":s.status,"boundary_error":s.boundary_error,"labels":s.labels,"roots":s.roots.to_vec(),"visited":s.visited,"last_index":s.last_index,"last_label":s.last_label,"active_count":s.active_count,"maximum_cells":s.maximum_cells,"finalized":s.finalized,"vectors":s.vectors,"baseline":s.baseline.to_bits(),"pairs":s.pairs,"pair_count":s.pair_count,"components":s.components.iter().map(|b|json!({"moments":b.moments.map(f32::to_bits),"bounds":b.bounds,"count":b.count,"max_count":b.max_count,"index":b.index,"label":b.label,"minimum":b.minimum,"state":b.state})).collect::<Vec<_>>()})
            }
        };
        writeln!(out, "{result}").unwrap();
    }
}
