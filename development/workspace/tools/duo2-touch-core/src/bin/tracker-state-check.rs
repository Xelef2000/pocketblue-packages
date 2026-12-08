#[path = "support/tracker_profile.rs"]
mod loader;
use duo2_touch_core::{
    tracker_filters,
    tracker_store::{Admission, Events, FrameState, Initialization, Preparation, Store},
};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn bytes(v: &Value) -> Vec<u8> {
    let s = v.as_str().unwrap();
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}
fn hex(b: &[u8]) -> String {
    b.iter().map(|b| format!("{b:02x}")).collect()
}
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let p = &root["profile"];
    let hp = loader::history(&p["updates"][0]["history"]);
    let jp = loader::jitter(&p["updates"][0]["jitter"]);
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let mut store = Store::default();
        store.records[0] = bytes(&q["record"]).try_into().unwrap();
        store.active = q["active"].as_u64().unwrap() as u8;
        store.identifier = q["identifier"].as_u64().unwrap() as u16;
        store.order = vec![0];
        let source = q["source"].as_u64().unwrap() as u8;
        let result = match q["op"].as_str().unwrap() {
            "open" => {
                let a = &p["admission"];
                let init = &a["profile"];
                let admission = Admission {
                    initialization: Initialization {
                        radius: init["radius"].as_i64().unwrap() as i32,
                        small_limits: std::array::from_fn(|i| {
                            init["small_limits"][i].as_u64().unwrap() as u16
                        }),
                    },
                    source,
                    kind: 5,
                    config_byte: 1,
                    irregular: 2,
                    margin: 2.,
                    bounds: loader::floats(&a["bounds"]),
                    blocked: [q["blocked"].as_u64().unwrap() as u8; 2],
                };
                let (incoming, index, reason) =
                    store.open(&bytes(&q["report"]).try_into().unwrap(), &admission);
                json!({"incoming":hex(&incoming),"index":index,"reason":reason})
            }
            "history" => json!(tracker_filters::history(
                &mut store,
                0,
                &hp,
                source,
                q["flag"].as_u64().unwrap() as u8,
                q["irregular"].as_u64().unwrap() as u8
            )
            .unwrap()),
            "jitter" => json!(tracker_filters::jitter(&mut store, 0, &jp, source).unwrap()),
            "prepare" => {
                let mut state = FrameState {
                    current_flag: q["flag"].as_u64().unwrap() as u8,
                    previous_flag: source,
                    ..Default::default()
                };
                let frame = Preparation {
                    delta: 0.01,
                    noise: source,
                    blocked: [1, 0],
                    irregular: q["irregular"].as_u64().unwrap() as u8,
                    carried: 1,
                    flag: 1,
                };
                let noise = state.prepare(&mut store, &frame, 100.);
                json!({"noise":noise,"flags":[state.previous_flag,state.current_flag,state.high_noise,state.enough_velocity]})
            }
            "events" => {
                let mut events = Events {
                    previous_sequence: q["previous"].as_u64().unwrap() as u16,
                    previous_timing_sequence: q["previous"].as_u64().unwrap() as u16,
                    consecutive: 3,
                    carried: 0,
                };
                let forced =
                    events.retire(&mut store, q["sequence"].as_u64().unwrap() as u16, source);
                let mut general: [u8; 192] = bytes(&q["general"]).try_into().unwrap();
                let event = events.timing(&mut general, 0);
                events.history(event, q["flag"].as_u64().unwrap() as u8, 0, 0);
                json!({"forced":forced,"event":event,"general":hex(&general),"consecutive":events.consecutive,"carried":events.carried})
            }
            _ => panic!("invalid operation"),
        };
        writeln!(out,"{}",json!({"result":result,"records":store.records.iter().map(|t|hex(t)).collect::<Vec<_>>(),"history":store.histories[0].iter().map(|b|hex(b)).collect::<Vec<_>>(),"active":store.active,"opened":store.opened,"identifier":store.identifier,"order":store.order})).unwrap();
        out.flush().unwrap();
    }
}
