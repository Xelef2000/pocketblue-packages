//! Persistent native replay harness. JSON transport is test-only.
use duo2_pen_core::{
    calibration_bundle::Bundle,
    framing,
    native_pipeline::{Host, Pipeline},
    recent,
};
use serde_json::{json, Value};
use std::{
    cell::Cell,
    io::{self, BufRead, Write},
    path::Path,
    rc::Rc,
};
struct ReplayHost {
    wall: i64,
    writes: u64,
}
impl recent::Providers for ReplayHost {
    fn time(&mut self) -> Result<i64, String> {
        Ok(self.wall)
    }
    fn random_available(&self) -> bool {
        false
    }
    fn seed(&mut self, _: u32) -> Result<(), String> {
        Err("replay random source unavailable".into())
    }
    fn random(&mut self) -> Result<i32, String> {
        Err("replay random source unavailable".into())
    }
}
impl Host for ReplayHost {
    fn persist_history(&mut self, _: &[u8; 241]) -> Result<(), String> {
        self.writes += 1;
        Ok(())
    }
}
fn decode(v: &Value) -> Result<Vec<u8>, String> {
    let s = v.as_str().ok_or("missing bytes")?;
    if !s.is_ascii() || s.len() % 2 != 0 || s.len() > 131072 {
        return Err("invalid bundle hex".into());
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).map_err(|e| e.to_string()))
        .collect()
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    let bundle = Bundle::load(Path::new(args.get(1).ok_or("missing bundle")?))?;
    let lengths =
        framing::input_lengths(&std::fs::read(args.get(2).ok_or("missing descriptor")?)?)?;
    let clock = Rc::new(Cell::new(0i64));
    let now = clock.clone();
    let mut core = Pipeline::new(bundle, move || Ok(now.get()))?;
    let mut host = ReplayHost { wall: 0, writes: 0 };
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        clock.set(
            q["timestamp_ns"]
                .as_i64()
                .ok_or("missing monotonic clock")?,
        );
        host.wall = q["wall_seconds"].as_i64().ok_or("missing wall clock")?;
        let bytes = decode(&q["bytes"])?;
        let mut frames = Vec::new();
        let mut error = None;
        for (offset, frame) in framing::split(&bytes, &lengths)? {
            match core.frame(frame,&mut host){Ok(Some(windows))=>frames.push(json!({"hid_seq":q["seq"],"offset":offset,"id":frame[0],"timestamp_ns":clock.get(),"windows":windows.into_iter().map(|w|json!({"type":w.kind,"lift":w.lift,"report_count":w.reports.len(),"intermediate_reports_hex":w.reports.iter().map(|r|hex(r)).collect::<Vec<_>>()})).collect::<Vec<_>>()})),Ok(None)=>{},Err(e)=>{error=Some(e);break;}}
        }
        writeln!(
            out,
            "{}",
            json!({"frames":frames,"storage_writes":host.writes,"error":error})
        )?;
        out.flush()?;
        if error.is_some() {
            break;
        }
    }
    Ok(())
}
