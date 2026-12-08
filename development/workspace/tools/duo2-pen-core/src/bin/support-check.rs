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
fn run(q: &Value) -> Result<Value, E> {
    use duo2_pen_core::support_state::*;
    match q["op"].as_str().ok_or("missing op")? {
        "antenna" => {
            let r = antenna(
                get(&q["axis"])?,
                get(&q["antenna"])?,
                get(&q["margin"])?,
                &get::<Vec<[u8; 4]>>(&q["regions"])?,
                get(&q["stitched"])?,
                &get::<Vec<u8>>(&q["lookup"])?,
                get(&q["flip"])?,
                get(&q["swap"])?,
            );
            Ok(match r {
                Ok(v) => json!({"ok":v}),
                Err(_) => json!({"error":true}),
            })
        }
        "suspension" => {
            let mut s = Suspension {
                pending: get(&q["pending"])?,
            };
            let mut reports: Vec<_> = get::<Vec<[u32; 2]>>(&q["reports"])?
                .into_iter()
                .map(|v| SuspendedReport {
                    window: v[0],
                    category: v[1],
                })
                .collect();
            let r = s.update(&mut reports, &get::<Vec<usize>>(&q["incoming"])?);
            Ok(
                json!({"ok":{"pending":s.pending,"reports":reports.iter().map(|r|[r.window,r.category]).collect::<Vec<_>>(),"result":match r{Ok(v)=>json!({"ok":v}),Err(_)=>json!({"error":true})}}}),
            )
        }
        "history" => {
            let mut s = BorderHistory {
                data: bytes(&q["data"])?,
            };
            let mut out = Vec::new();
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let r = match a["op"].as_str().ok_or("missing history op")? {
                    "reset" => {
                        s.reset(bytes(&a["defaults"])?);
                        json!(null)
                    }
                    "update" => {
                        s.update(bytes(&a["values"])?);
                        json!(null)
                    }
                    "history" => json!(hex(&s.history(get(&a["kind"])?))),
                    "position" => {
                        s.new_position(
                            &bytes(&a["auxiliary"])?,
                            get(&a["kind"])?,
                            bytes(&a["defaults"])?,
                        );
                        json!(null)
                    }
                    "trigger" => json!(s.trigger(
                        &bytes(&a["source"])?,
                        &bytes(&a["output"])?,
                        get(&a["criterion"])?,
                        get(&a["ring"])?,
                        get(&a["enabled"])?
                    )),
                    "handle" => {
                        let mut o = bytes(&a["output"])?;
                        let mut aux = bytes(&a["auxiliary"])?;
                        let mut scenario = bytes(&a["scenario"])?;
                        let r = handle_history(
                            &mut o,
                            &mut aux,
                            &mut scenario,
                            get(&a["kind"])?,
                            &get::<Vec<u32>>(&a["categories"])?,
                        );
                        json!({"output":hex(&o),"auxiliary":hex(&aux),"scenario":hex(&scenario),"error":r.is_err()})
                    }
                    _ => return Err("unknown history op".into()),
                };
                out.push(json!({"data":hex(&s.data),"result":r}));
            }
            Ok(json!({"ok":out}))
        }
        _ => Err("unknown op".into()),
    }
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
