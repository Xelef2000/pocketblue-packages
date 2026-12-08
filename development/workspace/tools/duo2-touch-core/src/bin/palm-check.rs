use duo2_touch_core::palm::{Palm, Profile};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn main() {
    let mut p = Palm::new(Profile {
        enabled: true,
        decay_limit: 1000,
        rows: 21,
        columns: 15,
        shift: 1,
        dimensions: [30, 42],
        spacing: 1,
        duration: 200,
        configured: 1,
    })
    .unwrap();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let result = match q["op"].as_str().unwrap() {
            "advance" => json!(p.advance(
                q["sequence"].as_u64().unwrap() as u16,
                q["pen"].as_u64().unwrap() as u8,
                q["source"].as_u64().unwrap() as u8
            )),
            "decay" => json!(p.decay(q["sequence"].as_u64().unwrap() as u16)),
            "observe" => {
                p.observe();
                Value::Null
            }
            "lookup" => json!(p
                .lookup([
                    q["x"].as_f64().unwrap() as f32,
                    q["y"].as_f64().unwrap() as f32
                ])
                .unwrap()),
            "write" => {
                let bounds = std::array::from_fn(|i| q["bounds"][i].as_u64().unwrap() as usize);
                let labels: Vec<u8> = q["labels"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| v.as_u64().unwrap() as u8)
                    .collect();
                let roots = std::array::from_fn(|i| if i < 3 { 1 } else { i as u8 });
                json!(p
                    .write(
                        bounds,
                        &labels,
                        &roots,
                        1,
                        q["flag"].as_u64().unwrap() as u8,
                        q["inline"] == true
                    )
                    .unwrap())
            }
            _ => panic!("invalid operation"),
        };
        writeln!(out,"{}",json!({"result":result,"first":format!("{:x}",Sha256::digest(p.first)),"second":format!("{:x}",Sha256::digest(p.second)),"map_remaining":p.map_remaining,"map_previous":p.map_previous,"remaining":p.remaining,"previous":p.previous,"current":p.current,"active":p.active})).unwrap();
        out.flush().unwrap();
    }
}
