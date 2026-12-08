use duo2_pen_core::{
    calibration_bundle::Bundle,
    calibration_memory::{Overlay, View},
    Program,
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
fn run(
    bundle: &Bundle,
    programs: &HashMap<String, Program>,
    whole: &Value,
) -> Result<Value, String> {
    use duo2_pen_core::{
        analog_zero, blackprint, calibration_bindings, calibration_position, process_flow,
        process_runtime,
    };
    let q = &whole["process_query"];
    let mut b = process_flow::Buffers {
        state: bytes(&q["state"])?,
        source: bytes(&q["source"])?,
        output: bytes(&q["output"])?,
        digital: [0; 0x34],
        magnitude_input: [0; 0x68],
    };
    let object = q["object_token"].as_u64().ok_or("missing object")?;
    let address = q["initialize"]["address"]
        .as_u64()
        .ok_or("missing source address")?;
    let view = View {
        memory: &bundle.memory,
        overlays: vec![
            Overlay {
                address: object,
                bytes: &b.state,
            },
            Overlay {
                address,
                bytes: &b.source,
            },
        ],
    };
    let setup = calibration_bindings::processing(
        &view,
        object,
        address,
        view.u64(bundle.symbol("_ZN13PenProcessing5mpIirE")?)?,
    )?;
    let mut database: Vec<u8> =
        serde_json::from_value(q["database"].clone()).map_err(|e| e.to_string())?;
    let values: [u32; 4] =
        serde_json::from_value(q["initial_history"].clone()).map_err(|e| e.to_string())?;
    let mut history = analog_zero::History {
        last: q["initial_last"].as_u64().ok_or("missing history")? as u32,
        values: values.map(f32::from_bits),
    };
    let mut blackprint = blackprint::BlackPrint {
        data: [0; 0x20],
        config: [0; 0x200],
        roi: [0; 4],
        thresholds: [0; 2],
        signals: [Vec::new(), Vec::new()],
        peaks: [0; 2],
        second: [0; 2],
        powers: [0; 2],
        dfts: [0; 0x600],
    };
    let mut scratch = process_runtime::Scratch {
        position: bytes(&whole["position_scratch"])?,
        ink: bytes(&whole["ink_scratch"])?,
        beacon: bytes(&q["beacon"]["outer_scratch"])?,
        pressure: bytes(&q["pressure"]["scratch"])?,
        analog: bytes(&q["pressure"]["analog_scratch"])?,
    };
    let mut runtime = process_runtime::Runtime {
        setup: &setup,
        calibration: Some(process_runtime::NativeCalibration {
            memory: &bundle.memory,
            analog_output_token: q["analog"]["output_token"]
                .as_u64()
                .ok_or("missing output token")?,
        }),
        position: calibration_position::Binding::Native {
            memory: &bundle.memory,
            programs,
            object: object + 0xa8,
            roi: [
                b.source[7..9].try_into().unwrap(),
                b.source[9..11].try_into().unwrap(),
            ],
        },
        magnitude: None,
        pressure: None,
        analog: None,
        beacon: None,
        analog_history: &mut history,
        blackprint: &mut blackprint,
        database: &mut database,
        scratch: &mut scratch,
    };
    let error = process_flow::run(&mut b, &mut runtime).err();
    Ok(
        json!({"state":hex(&b.state),"source":hex(&b.source),"output":hex(&b.output),"database":database,"last":history.last,"history":history.values.map(f32::to_bits),"error":error}),
    )
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args()
        .nth(1)
        .ok_or("usage: process-calibration-check DIRECTORY")?;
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
