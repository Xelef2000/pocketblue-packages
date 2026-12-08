//! JSON-lines differential harness; not a device service.
use duo2_touch_core::packet::{self, Auxiliary};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
fn hex(b: &[u8]) -> String {
    b.iter().map(|b| format!("{b:02x}")).collect()
}
fn update(a: Auxiliary) -> Value {
    let (kind,values)=match a {
        Auxiliary::Header(a,b,c)=>("header",json!([a,b,c])),
        Auxiliary::Irregular(a,b)=>("irregular",json!([a,b])),
        Auxiliary::Gain(v)=>("gain",json!(v)),
        Auxiliary::NoisePen(v)=>("noise_pen",json!(v)),
        Auxiliary::Scan(a,b)=>("scan",json!([a,b])),
        Auxiliary::Empty=>("empty",json!([])),
        Auxiliary::Telemetry(v)=>("telemetry_opaque",json!([hex(&v)])),
        Auxiliary::Topology(v)=>("topology",json!([hex(&v)])),
        Auxiliary::FrequencyNoise(a,b)=>("frequency_noise",json!([a,b])),
        Auxiliary::FirmwareBlobs(v)=>("firmware_blobs",json!([v.into_iter().map(|b|json!({"xy_bits":b.xy_bits,"bounds":b.bounds,"classification":b.classification,"noise":b.noise,"flags":b.flags,"border_flags":b.border_flags,"age":b.age,"area":b.area})).collect::<Vec<_>>()]))
    };
    json!({"kind":kind,"values":values})
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let route_only = args.as_slice() == ["--route"];
    if !args.is_empty() && !route_only {
        return Err("usage: packet-check [--route]".into());
    }
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let s = q["hex"].as_str().ok_or("missing hex")?;
        if s.len() > 131072 || !s.is_ascii() || s.len() % 2 != 0 {
            return Err("invalid frame hex".into());
        }
        let b = (0..s.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&s[i..i + 2], 16))
            .collect::<Result<Vec<_>, _>>()?;
        if route_only {
            let result = match packet::decode_for_touch(&b) {
                Ok(Some(p)) => json!({"route":"touch","unchanged":packet::decode(&b)==Ok(p)}),
                Ok(None) => json!({"route":"pen"}),
                Err(_) => json!({"route":"error"}),
            };
            writeln!(out, "{result}")?;
            continue;
        }
        let result = match packet::decode(&b) {
            Ok(p) => {
                json!({"region":p.region,"scan_time":p.scan_time,"heat":p.heat.map(|h|hex(h.as_ref())),"auxiliary":p.auxiliary.into_iter().map(update).collect::<Vec<_>>(),"skipped_sections":p.skipped})
            }
            Err(e) => json!({"error":e.message,"offset":e.offset,"code":e.code}),
        };
        writeln!(out, "{result}")?;
        out.flush()?;
    }
    Ok(())
}
