use duo2_touch_core::{packet, pair::Stream};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
fn hash(b: &[u8]) -> String {
    format!("{:x}", Sha256::digest(b))
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut s = Stream::default();
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        if q["reset"] == true {
            s = Stream::default();
            writeln!(out, "{{\"reset\":true}}")?;
            out.flush()?;
            continue;
        }
        let h = q["hex"].as_str().ok_or("missing hex")?;
        if !h.is_ascii() || h.len() > 131072 || h.len() % 2 != 0 {
            return Err("invalid hex".into());
        }
        let b = (0..h.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&h[i..i + 2], 16))
            .collect::<Result<Vec<_>, _>>()?;
        let p = packet::decode(&b).map_err(|e| format!("{e:?}"))?;
        let input = s.push(&p)?;
        let panels=s.panels.iter().map(|p|json!({"enabled":u8::from(p.enabled),"heat_available":u8::from(p.heat_available),"cycle":p.cycle,"heat_sha256":hash(&p.heat),"noise":p.noise,"noise_count":p.noise_count,"noise_present":u8::from(p.noise_present),"status":p.status,"status_present":u8::from(p.status_present)})).collect::<Vec<_>>();
        let result = json!({"packets":s.packets,"pairs":s.pairs,"panels":panels,"windows_sha256":s.windows.iter().map(|w|hash(w)).collect::<Vec<_>>(),"input":input.map(|i|json!({"region":i.region,"sequence":i.sequence,"heat_sha256":hash(&i.heat),"noise":i.noise,"rows_sha256":hash(&i.rows)}))});
        writeln!(out, "{result}")?;
        out.flush()?;
    }
    Ok(())
}
