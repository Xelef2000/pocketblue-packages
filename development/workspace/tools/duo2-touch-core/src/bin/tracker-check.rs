#[path = "support/tracker_profile.rs"]
mod loader;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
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
fn digest(v: &[u8]) -> String {
    format!("{:x}", Sha256::digest(v))
}
fn main() {
    let root: Value =
        serde_json::from_slice(&std::fs::read(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let p = &root["profile"];
    let cfg = loader::pipeline(p);
    let mut t = loader::initial(p);
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        if q["reset"] == true {
            t = loader::initial(p);
            writeln!(out, "{{\"reset\":true}}").unwrap();
            out.flush().unwrap();
            continue;
        }
        let reports: Vec<_> = q["reports"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| bytes(v).try_into().unwrap())
            .collect();
        let result = t
            .push(
                &reports,
                bytes(&q["general"]).try_into().unwrap(),
                &cfg,
                q["gate"].as_u64().unwrap() as u8,
                q["detector_event"].as_bool().unwrap(),
                q["heat"].as_bool().unwrap(),
                q["palm_gate"].as_u64().map(|v| v as u8),
            )
            .unwrap();
        writeln!(out,"{}",json!({"reports":hex(&t.buffers[t.buffer_index].data),"incoming":result.incoming.iter().map(|v|hex(v)).collect::<Vec<_>>(),"feedback":result.feedback,"general":hex(&result.general),"actions":result.actions,"records":digest(&t.store.records.iter().flatten().copied().collect::<Vec<_>>()),"histories":t.store.histories.iter().map(|h|h.iter().map(|v|hex(v)).collect::<Vec<_>>()).collect::<Vec<_>>(),"order":t.store.order,"active":t.store.active,"opened":t.store.opened,"identifier":t.store.identifier,"events":[t.events.previous_sequence as u32,t.events.previous_timing_sequence as u32,t.events.consecutive as u32,t.events.carried as u32],"flags":[t.state.previous_flag,t.state.current_flag],"blocked":t.state.blocked,"delta":t.state.delta.to_bits(),"high_noise":t.state.high_noise,"enough_velocity":t.state.enough_velocity,"dropped":t.detected.dropped,"groups":hex(&t.groups),"gaps":t.buffers[t.buffer_index].gaps})).unwrap();
        out.flush().unwrap();
    }
}
