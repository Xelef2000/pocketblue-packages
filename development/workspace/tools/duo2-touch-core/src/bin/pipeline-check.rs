use shadow_profile::detector as detector_loader;
#[path = "support/shadow_profile.rs"]
mod shadow_profile;
use duo2_touch_core::{packet, pipeline::Pipeline};
use serde_json::{json, Value};
use shadow_profile::tracker as tracker_loader;
use std::io::{self, BufRead, Write};
fn main() {
    let args: Vec<_> = std::env::args().collect();
    let d: Value = serde_json::from_slice(&std::fs::read(&args[1]).unwrap()).unwrap();
    let t: Value = serde_json::from_slice(&std::fs::read(&args[2]).unwrap()).unwrap();
    let new = || {
        if args.get(3).is_some_and(|s| s == "--clean") {
            shadow_profile::load(std::path::Path::new(&args[2]).parent().unwrap()).unwrap()
        } else {
            Pipeline::new(
                detector_loader::load(&d),
                tracker_loader::initial(&t["profile"]),
                tracker_loader::pipeline(&t["profile"]),
            )
        }
    };
    let mut p = new();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let result = if q["reset"] == true {
            p = new();
            json!({"reset":true})
        } else {
            let s = q["hex"].as_str().unwrap();
            let bytes: Vec<_> = (0..s.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
                .collect();
            let packet = packet::decode(&bytes).unwrap();
            match p.push(&packet).unwrap() {
                None => json!(null),
                Some(r) => {
                    json!({"reports":r.iter().map(|b|format!("{b:02x}")).collect::<String>(),"counts":[p.paired,p.firmware_frames,p.irregular,p.handoffs]})
                }
            }
        };
        writeln!(out, "{result}").unwrap();
        out.flush().unwrap();
    }
}
