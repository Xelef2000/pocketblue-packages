use duo2_pen_core::{
    calibration_bundle::Bundle,
    calibration_memory::{Overlay, View},
    calibration_position, position_flow, Program,
};
use serde_json::{json, Value};
use std::{
    collections::HashMap,
    io::{self, BufRead, Write},
    path::Path,
};
fn bytes<const N: usize>(v: &Value) -> Result<[u8; N], String> {
    let s = v.as_str().ok_or("expected hex")?;
    if !s.is_ascii() || s.len() != N * 2 {
        return Err("invalid snapshot size".into());
    }
    let mut a = [0; N];
    for (i, b) in a.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|e| e.to_string())?;
    }
    Ok(a)
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|x| format!("{x:02x}")).collect()
}
fn run(bundle: &Bundle, programs: &HashMap<String, Program>, q: &Value) -> Result<Value, String> {
    let mut data = bytes::<0xd70>(&q["data"])?;
    let mut source = bytes::<0x408>(&q["ink_source"])?;
    let mut raw = bytes::<0x600>(&q["raw"])?;
    let mut out = bytes::<0x128>(&q["ink_out"])?;
    let mut scratch = bytes::<0x1000>(&q["ink_scratch"])?;
    let mut position_scratch = bytes::<40>(&q["position_scratch"])?;
    let mut database: Vec<u8> =
        serde_json::from_value(q["database"].clone()).map_err(|e| e.to_string())?;
    let roi: [[u8; 2]; 2] = serde_json::from_value(q["roi"].clone()).map_err(|e| e.to_string())?;
    let roi = [roi[0][0], roi[0][1], roi[1][0], roi[1][1]];
    let object = bundle.manifest["manager"]
        .as_u64()
        .ok_or("missing manager address")?
        .checked_add(0x1c40 + 0xa8)
        .ok_or("position address overflow")?;
    let input_address = 0x100000000;
    let db = bundle.memory.read(0xc2e238, 8)?;
    let db = u64::from_le_bytes(db.try_into().unwrap());
    let initial_data = data;
    let initial_source = source;
    let initial_database = database.clone();
    let view = View {
        memory: &bundle.memory,
        overlays: vec![
            Overlay {
                address: object,
                bytes: &initial_data,
            },
            Overlay {
                address: input_address,
                bytes: &initial_source,
            },
            Overlay {
                address: db,
                bytes: &initial_database,
            },
            Overlay {
                address: u64::from_le_bytes(source[0x298..0x2a0].try_into().unwrap()),
                bytes: &roi,
            },
        ],
    };
    let error =
        calibration_position::with_position(&view, object, input_address, programs, |cfg| {
            position_flow::run(
                &mut data,
                &mut source,
                &mut raw,
                &mut out,
                &mut position_scratch,
                &mut scratch,
                &mut database,
                cfg,
            )
        })
        .err();
    Ok(
        json!({"data":hex(&data),"source":hex(&source),"raw":hex(&raw),"out":hex(&out),"scratch":hex(&scratch),"position_scratch":hex(&position_scratch),"database":database,"error":error}),
    )
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args()
        .nth(1)
        .ok_or("usage: position-calibration-check DIRECTORY")?;
    let bundle = Bundle::load(Path::new(&path))?;
    let mut programs = HashMap::new();
    for (id, value) in bundle.programs.as_object().ok_or("invalid models")? {
        programs.insert(id.clone(), Program::from_json(value)?);
    }
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let r = match run(&bundle, &programs, &q) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e}),
        };
        serde_json::to_writer(&mut out, &r)?;
        writeln!(out)?;
        out.flush()?;
    }
    Ok(())
}
