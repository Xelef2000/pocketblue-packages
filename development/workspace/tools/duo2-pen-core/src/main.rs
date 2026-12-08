//! Private JSON fixture validation harness, not a device daemon.
use duo2_pen_core::Program;
use serde_json::Value;
use std::{
    collections::HashMap,
    io::{self, BufRead, Write},
};
fn run() -> Result<(), Box<dyn std::error::Error>> {
    let stream = std::env::args().any(|arg| arg == "--stream");
    let path = std::env::args()
        .nth(1)
        .ok_or("usage: duo2-pen-core PROGRAMS.json < queries.jsonl")?;
    let data: HashMap<String, Value> = serde_json::from_reader(std::fs::File::open(path)?)?;
    let programs = data
        .into_iter()
        .map(|(id, v)| Program::from_json(&v).map(|p| (id, p)))
        .collect::<Result<HashMap<_, _>, _>>()?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let id = q["model"].as_str().ok_or("missing model")?;
        let features: [u64; 25] = serde_json::from_value(q["features"].clone())?;
        let bits = programs
            .get(id)
            .ok_or("unknown model")?
            .evaluate(&features)?;
        writeln!(out, "{bits}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1)
    }
}
