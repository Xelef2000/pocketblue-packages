#[path = "support/tracker_profile.rs"]
mod loader;
use duo2_touch_core::{tracker_coordinates, tracker_post, tracker_store::Store, tracker_update};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn bytes(v: &Value) -> Vec<u8> {
    let s = v.as_str().unwrap();
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn num(v: &Value, k: &str) -> u8 {
    v[k].as_u64().unwrap() as u8
}
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let p = &root["profile"];
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let mut store = Store::default();
        if let Some(records) = q["records"].as_array() {
            for (i, r) in records.iter().enumerate() {
                store.records[i] = bytes(r).try_into().unwrap();
                store.order.push(i);
            }
            store.active = num(&q, "active");
            for (i, h) in q["histories"].as_array().unwrap().iter().enumerate() {
                store.histories[i] = h
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| bytes(v).try_into().unwrap())
                    .collect();
            }
        }
        let result = match q["op"].as_str().unwrap() {
            "detected" => {
                let mut cfg = loader::detected(&p["detected"]);
                cfg.aspect.enabled = num(&q, "aspect");
                let mut state = tracker_coordinates::Detected {
                    dropped: num(&q, "dropped"),
                };
                let reports: Vec<_> = q["reports"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| bytes(v).try_into().unwrap())
                    .collect();
                let noise: Vec<_> = q["snrs"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| v.as_u64().unwrap() as u16)
                    .collect();
                let incoming = state
                    .prepare(&reports, &cfg, &noise, num(&q, "source"))
                    .unwrap();
                json!({"incoming":incoming.iter().map(|v|hex(v)).collect::<Vec<_>>(),"dropped":state.dropped})
            }
            "update" => {
                let mut cfg = loader::update(&p["updates"][0]);
                cfg.motion.reported.noise = num(&q, "noise");
                cfg.motion.reported.previous_source = num(&q, "previous_source");
                let snrs: Vec<_> = q["snrs"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| v.as_u64().unwrap() as u16)
                    .collect();
                let frame = tracker_update::Frame {
                    interval: q["interval"].as_f64().unwrap() as f32,
                    source: num(&q, "source"),
                    special: num(&q, "special"),
                    region: num(&q, "region"),
                    gate: num(&q, "gate"),
                    irregular: num(&q, "irregular"),
                    thresholds: &[],
                    snrs: &snrs,
                    count: 0,
                };
                let (incoming, reason) = tracker_update::update(
                    &mut store,
                    0,
                    &bytes(&q["report"]).try_into().unwrap(),
                    &cfg,
                    &frame,
                )
                .unwrap();
                json!({"incoming":hex(&incoming),"reason":reason})
            }
            "close" => {
                let mut cfg = loader::closure(&p["closure"]);
                cfg.high_noise = num(&q, "noise");
                let frame = tracker_update::CloseFrame {
                    source: num(&q, "source"),
                    noise: num(&q, "noise"),
                    delta: q["interval"].as_f64().unwrap() as f32,
                };
                let reasons = tracker_update::close_all(
                    &mut store,
                    &cfg,
                    &frame,
                    num(&q, "carried"),
                    num(&q, "irregular"),
                    num(&q, "previous_source"),
                    frame.delta,
                    6.,
                );
                json!({"reasons":reasons})
            }
            "post" => {
                let cfg = loader::post(&p["post"]);
                let mut reports = tracker_post::Reports {
                    data: bytes(&q["output"]).try_into().unwrap(),
                    gaps: [0; 5],
                };
                let feedback = tracker_post::process(
                    &mut store,
                    &mut reports,
                    &cfg,
                    q["sequence"].as_u64().unwrap() as u16,
                    num(&q, "previous_source"),
                    num(&q, "source"),
                    num(&q, "forward_source"),
                )
                .unwrap();
                json!({"output":hex(&reports.data),"gaps":reports.gaps,"feedback":feedback})
            }
            _ => panic!("unknown stage"),
        };
        let mut result = result;
        if q["op"] != "detected" {
            result["records"] = json!(store
                .order
                .iter()
                .map(|&i| hex(&store.records[i]))
                .collect::<Vec<_>>());
            result["histories"] = json!(store
                .order
                .iter()
                .map(|&i| store.histories[i]
                    .iter()
                    .map(|v| hex(v))
                    .collect::<Vec<_>>())
                .collect::<Vec<_>>());
            result["active"] = json!(store.active);
        }
        writeln!(out, "{result}").unwrap();
        out.flush().unwrap();
    }
}
