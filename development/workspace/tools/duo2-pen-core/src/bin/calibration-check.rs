use duo2_pen_core::{
    calibration_bindings,
    calibration_bundle::Bundle,
    calibration_memory::{Overlay, View},
};
use serde_json::{json, Value};
use std::{
    io::{self, BufRead, Write},
    path::Path,
};
fn decode(v: &Value) -> Result<Vec<u8>, String> {
    let s = v.as_str().ok_or("expected hex")?;
    if !s.is_ascii() || s.len() % 2 != 0 {
        return Err("invalid hex".into());
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).map_err(|e| e.to_string()))
        .collect()
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn run(bundle: &Bundle, q: &Value) -> Result<Value, String> {
    if q["op"] == "magnitude" {
        let data = decode(&q["data"])?;
        let source: [u8; 0x68] = decode(&q["source"])?
            .try_into()
            .map_err(|_| "invalid magnitude input")?;
        let object = q["object_token"]
            .as_u64()
            .ok_or("missing magnitude object")?;
        let view = View {
            memory: &bundle.memory,
            overlays: vec![Overlay {
                address: object,
                bytes: &data,
            }],
        };
        let c = calibration_bindings::magnitude(&view, object, &source)?;
        return Ok(
            json!({"lookup_present":c.lookup_present,"indices":c.indices,"axis_lookup":c.axis_lookup,"sigma":c.sigma,"peak_policy":c.peak_policy,"regions":c.regions,"selected_region":c.selected_region,"edge_gain":c.edge_gain.to_bits(),"threshold_base":c.threshold_base,"minimum_multiplier":c.minimum_multiplier,"radius":c.radius,"power_indices":c.power_indices,"compensation_thresholds":c.compensation_thresholds,"shift":c.compensation.shift,"selections":c.compensation.selections,"local_multiplier":c.compensation.local_multiplier}),
        );
    }
    let state = decode(&q["state"])?;
    let source = decode(&q["source"])?;
    let object = q["object_token"].as_u64().ok_or("missing object")?;
    let address = q["initialize"]["address"]
        .as_u64()
        .ok_or("missing source address")?;
    let view = View {
        memory: &bundle.memory,
        overlays: vec![
            Overlay {
                address: object,
                bytes: &state,
            },
            Overlay {
                address,
                bytes: &source,
            },
        ],
    };
    let hover = view.u64(bundle.symbol("_ZN13PenProcessing5mpIirE")?)?;
    let s = calibration_bindings::processing(&view, object, address, hover)?;
    let level = q["power"]["hover"].as_u64().ok_or("missing hover")? as usize;
    let coefficients = s
        .power_coefficients
        .get(level)
        .ok_or("invalid hover")?
        .map(|p| p.map(f32::to_bits));
    Ok(
        json!({"config":hex(&s.config),"enabled":s.enabled,"tables":s.tables,"counts":s.counts,"regions":s.regions,"contact":hex(&s.contact),"hover_thresholds":s.hover_thresholds,"power_coefficients":coefficients,"magnitude_modes":s.magnitude_modes,"border_defaults":hex(&s.border_defaults),"legacy_threshold":s.legacy_threshold,"legacy_mappings":s.legacy_mappings,"region":s.region}),
    )
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args()
        .nth(1)
        .ok_or("usage: calibration-check DIRECTORY")?;
    let bundle = Bundle::load(Path::new(&path))?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&bundle, &q) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e}),
        };
        serde_json::to_writer(&mut out, &result)?;
        writeln!(out)?;
        out.flush()?;
    }
    Ok(())
}
