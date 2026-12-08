//! Offline owned track lifecycle differential harness.
use duo2_touch_core::assignment;
use duo2_touch_core::detection::{EncodedBlob, Otfc, Store};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn main() {
    let mut store = Store::default();
    let mut otfc = Otfc {
        enabled: true,
        threshold: 0.1,
        delay: 3,
        limits: [10, 10],
        quality_limit: 100,
        aggregate: [65535, 0, 65535, 0],
        allowed: [1; 3],
    };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let index = q["index"].as_u64().unwrap_or(0) as usize;
        let blob = || -> EncodedBlob {
            let hex = q["blob"].as_str().unwrap();
            let bytes: Vec<u8> = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
                .collect();
            bytes.try_into().unwrap()
        };
        let result = match q["op"].as_str().unwrap() {
            "open" => json!(store.open(
                &blob(),
                q["strength"].as_f64().unwrap() as f32,
                q["threshold"].as_f64().unwrap() as f32,
                q["count"].as_u64().unwrap() as usize,
                q["frame"].as_u64().unwrap() as u8
            )),
            "update" => json!(store.update(
                index,
                &blob(),
                q["count"].as_u64().unwrap() as usize,
                q["weight"].as_f64().unwrap() as f32,
                q["frame"].as_u64().unwrap() as u8,
                &mut otfc
            )),
            "match" => {
                let blobs: Vec<EncodedBlob> = q["blobs"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| {
                        let hex = v.as_str().unwrap();
                        let bytes: Vec<u8> = (0..hex.len())
                            .step_by(2)
                            .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
                            .collect();
                        bytes.try_into().unwrap()
                    })
                    .collect();
                let profile = assignment::Profile {
                    scale: [32.; 2],
                    cost_squared_limit: 10000,
                    normal_limit: 5.,
                    special_limit: 8.,
                    open_threshold: 0.04,
                    update_weight: 0.5,
                    signals: std::array::from_fn(|i| i as f32 / 256.),
                };
                let actions = assignment::apply(
                    &mut store,
                    &blobs,
                    &profile,
                    q["previous_count"].as_u64().unwrap() as usize,
                    q["frame"].as_u64().unwrap() as u8,
                    &mut otfc,
                )
                .unwrap();
                json!(actions
                    .iter()
                    .map(|a| json!([a.kind, a.track, a.blob]))
                    .collect::<Vec<_>>())
            }
            "status" => {
                store.set_status(index, q["value"].as_u64().unwrap() as u32);
                Value::Null
            }
            "kind" => {
                store.set_kind(index, q["value"].as_u64().unwrap() as u32);
                Value::Null
            }
            "tick" => {
                store.tick(index, q["value"].as_u64().unwrap() as u8);
                Value::Null
            }
            _ => panic!("invalid action"),
        };
        let mut hash = Sha256::new();
        for record in store.records.iter() {
            hash.update(record);
        }
        writeln!(out,"{}",json!({"result":result,"active":store.active,"allocated":store.allocated,"records_sha256":format!("{:x}",hash.finalize()),"aggregate":otfc.aggregate,"allowed":otfc.allowed})).unwrap();
        out.flush().unwrap();
    }
}
