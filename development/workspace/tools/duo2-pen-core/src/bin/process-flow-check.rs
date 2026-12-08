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
struct Probe {
    trace: Vec<String>,
    cfg: [u8; 13],
    digital: [u8; 0x34],
    beacon: [u8; 16],
    common: u32,
}
impl duo2_pen_core::process_flow::Stages for Probe {
    fn contact_config(&self) -> [u8; 13] {
        self.cfg
    }
    fn execute(
        &mut self,
        stage: duo2_pen_core::process_flow::Stage,
        b: &mut duo2_pen_core::process_flow::Buffers,
    ) -> Result<(), String> {
        use duo2_pen_core::process_flow::Stage::*;
        self.trace.push(format!("{stage:?}"));
        match stage {
            BeaconCopy => b.state[0x18..0x28].copy_from_slice(&self.beacon),
            CommonPosition => b.output[0xd4..0xd8].copy_from_slice(&self.common.to_le_bytes()),
            Magnitudes => b.digital = self.digital,
            BeaconSnr => b.output[0x150..0x174].fill(0),
            AnalogZero => {
                b.output[0x134..0x14c].fill(0);
                b.output[0x14c] = u8::from(b.source[0x12e9] == 1);
            }
            Legacy => {
                for (o, n) in [(0xb8, 4), (0xdc, 2), (0x1c, 4), (0x174, 4)] {
                    b.output[o..o + n].fill(0);
                }
            }
            _ => {}
        }
        Ok(())
    }
}
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::process_flow::*;
    let mut b = Buffers {
        state: bytes(&q["state"])?,
        output: bytes(&q["output"])?,
        source: bytes(&q["source"])?,
        digital: [0; 0x34],
        magnitude_input: [0; 0x68],
    };
    let mut p = Probe {
        trace: vec![],
        cfg: bytes(&q["cfg"])?,
        digital: bytes(&q["digital"])?,
        beacon: bytes(&q["beacon"])?,
        common: get(&q["common"])?,
    };
    let error = duo2_pen_core::process_flow::run(&mut b, &mut p).err();
    Ok(json!({"ok":{"state":hex(&b.state),"output":hex(&b.output),"trace":p.trace,"error":error}}))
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
