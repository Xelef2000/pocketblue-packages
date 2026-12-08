use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn bytes<const N: usize>(v: &Value) -> Result<[u8; N], E> {
    let s = v.as_str().ok_or("expected hex")?;
    if s.len() != N * 2 {
        return Err("invalid snapshot size".into());
    }
    let mut out = [0; N];
    for (i, b) in out.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16)?;
    }
    Ok(out)
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn get<T: serde::de::DeserializeOwned>(v: &Value) -> Result<T, E> {
    Ok(serde_json::from_value(v.clone())?)
}

use duo2_pen_core::post_flow::{self, Buffers, Stages};
struct Probe {
    trace: Vec<&'static str>,
    status: u32,
    category: u32,
    report: [u8; 0x1d0],
    speed: Vec<u8>,
}
impl Stages for Probe {
    fn digital(&mut self, b: &mut Buffers) -> Result<(), String> {
        self.trace.push("Digital");
        b.data[0x16eb] ^= 0x51;
        Ok(())
    }
    fn zero(&mut self, b: &mut Buffers) -> Result<(), String> {
        self.trace.push("Zero");
        b.output[0x140..0x18d].copy_from_slice(&self.report[0x140..0x18d]);
        Ok(())
    }
    fn track(&mut self, b: &mut Buffers) -> Result<u32, String> {
        self.trace.push("Track");
        b.category = self.category;
        b.head = 0;
        b.current.copy_from_slice(&self.report[..0xc8]);
        Ok(self.status)
    }
    fn speed(&mut self, b: &mut Buffers, input: &[u8; 0xc0]) -> Result<(), String> {
        self.trace.push("Speed");
        self.speed = input.to_vec();
        b.output[0x1ca..0x1cc].copy_from_slice(&[3, 7]);
        Ok(())
    }
    fn reports(&mut self, b: &mut Buffers) -> Result<(), String> {
        self.trace.push("Reports");
        b.output[0x123] = self.report[0x123];
        b.output[0x125] = self.report[0x125];
        b.output[0x190..0x199].copy_from_slice(&self.report[0x190..0x199]);
        b.data[0x16eb] ^= 0x72;
        Ok(())
    }
    fn reset(&mut self, b: &mut Buffers) -> Result<(), String> {
        self.trace.push("Reset");
        b.data[0x1048..0x104c].copy_from_slice(&0xabcu32.to_le_bytes());
        Ok(())
    }
}
fn run(q: &Value) -> Result<Value, E> {
    let mut b = Buffers {
        data: bytes(&q["data"])?,
        output: bytes(&q["output"])?,
        source: bytes(&q["source"])?,
        current: [0; 0xc8],
        category: 0,
        head: 0,
    };
    let mut stages = Probe {
        trace: vec![],
        status: get(&q["status"])?,
        category: get(&q["category"])?,
        report: bytes(&q["report"])?,
        speed: vec![],
    };
    let error = post_flow::run(&mut b, get(&q["injected"])?, &mut stages).err();
    Ok(
        json!({"ok":{"data":hex(&b.data),"output":hex(&b.output),"trace":stages.trace,"speed":hex(&stages.speed),"error":error}}),
    )
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|s| s == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&q) {
            Ok(v) => v,
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{r}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
