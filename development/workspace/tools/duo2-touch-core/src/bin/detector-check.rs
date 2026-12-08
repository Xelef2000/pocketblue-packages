//! Paired-input detector replay, deliberately excluding tracker and firmware paths.
#[path = "support/detector_profile.rs"]
mod loader;
use duo2_touch_core::{detector, pen_rejection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn digest(b: impl AsRef<[u8]>) -> String {
    format!("{:x}", Sha256::digest(b.as_ref()))
}
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let mut d = loader::load(&root);
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let result = if q["reset"] == true {
            d = loader::load(&root);
            json!({"reset":true})
        } else {
            let heat: Vec<u8> = q["heat"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_u64().unwrap() as u8)
                .collect();
            let noise: Vec<u16> = q["noise"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_u64().unwrap() as u16)
                .collect();
            let rows = std::array::from_fn(|i| q["rows"][i].as_u64().unwrap() as u8);
            let mut pen = pen_rejection::Frame {
                category: 180,
                ..Default::default()
            };
            match d.push(detector::Frame {
                heat: &heat,
                sequence: q["sequence"].as_u64().unwrap() as u16,
                noise: &noise,
                pen_source: 0,
                source: 0,
                pen: &mut pen,
                pen_position: None,
                rows: &rows,
                orientation_count: 2,
                frame_mode: 2,
            }) {
                Err(e) => json!({"error":e}),
                Ok(o) => {
                    let mut tracks = Sha256::new();
                    for t in d.store.records.iter() {
                        tracks.update(t);
                    }
                    let mut blobs = Sha256::new();
                    for b in &o.blobs {
                        blobs.update(b);
                    }
                    json!({"reports":digest(&d.reports.data),"tracks":format!("{:x}",tracks.finalize()),"blobs":format!("{:x}",blobs.finalize()),"labels":digest(&o.labels),"pairs":o.pairs,"active":d.store.active,"allocated":d.store.allocated,"blob_count":d.blob_count,"previous_sequence":d.previous_sequence,"pending":d.pending.counter,"tap":d.tap.palm_gate,"post":digest(d.post.state),"palm_first":digest(d.palm.first),"palm_second":digest(d.palm.second),"palm":[d.palm.map_remaining as u16,d.palm.map_previous,d.palm.remaining,d.palm.previous,d.palm.current,d.palm.active as u16],"otfc":{"aggregate":d.otfc.aggregate,"allowed":d.otfc.allowed},"vectors":d.profile.segmentation.vectors})
                }
            }
        };
        writeln!(out, "{result}").unwrap();
        out.flush().unwrap();
    }
}
