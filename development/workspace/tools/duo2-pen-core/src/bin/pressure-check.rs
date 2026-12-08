//! Offline differential adapter. No device access.
use duo2_pen_core::pressure::{self, BinCalibration, Curve, Digital, Smoother};
use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn get<T: DeserializeOwned>(q: &Value, key: &str) -> Result<T, E> {
    Ok(serde_json::from_value(q[key].clone())?)
}
fn run(q: &Value) -> Result<Value, E> {
    Ok(match q["op"].as_str().ok_or("missing op")? {
        "entry" => {
            let data: Vec<u8> = get(q, "data")?;
            let mut h = duo2_pen_core::entry::History::from_snapshot(
                data.try_into().map_err(|_| "expected 80-byte snapshot")?,
            )?;
            let mut states = Vec::new();
            for a in q["actions"].as_array().ok_or("missing actions")? {
                let result = match a[0].as_str().ok_or("missing action")? {
                    "reset" => {
                        h.reset();
                        Value::Null
                    }
                    "add" => {
                        h.add(
                            serde_json::from_value(a[1].clone())?,
                            serde_json::from_value(a[2].clone())?,
                        );
                        Value::Null
                    }
                    "remove" => {
                        h.remove_old(serde_json::from_value(a[1].clone())?);
                        Value::Null
                    }
                    "output" => json!(h.output(serde_json::from_value(a[1].clone())?)),
                    _ => return Err("unsupported history action".into()),
                };
                states.push(json!([h.snapshot().to_vec(), result]));
            }
            json!(states)
        }
        "smooth" => {
            let mut s = Smoother::new(f32::from_bits(get(q, "alpha")?), get(q, "threshold")?)?;
            if !q["previous"].is_null() {
                s.previous = get(q, "previous")?;
            }
            let actions: Vec<(u16, u32)> = get(q, "actions")?;
            json!(actions
                .into_iter()
                .map(|(p, t)| s.update(p, t))
                .collect::<Vec<_>>())
        }
        "adjust" => {
            let c: [[u32; 5]; 2] = get(q, "inverse")?;
            json!(pressure::adjust(
                get(q, "pressure")?,
                Curve {
                    mode: get(q, "mode")?,
                    coefficients: get(q, "coefficients")?
                },
                c.map(|row| row.map(f32::from_bits))
            )?)
        }
        "second" => {
            let p: Vec<u32> = get(q, "powers")?;
            json!(pressure::second_bin(
                get(q, "peak")?,
                get(q, "first")?,
                get(q, "last")?,
                get(q, "mask")?,
                &p
            )?)
        }
        "index" => {
            let p: Vec<u32> = get(q, "powers")?;
            let rows = q["table"].as_array().ok_or("missing table")?;
            if rows.len() != 10 {
                return Err("expected ten calibration rows".into());
            }
            let mut table = [BinCalibration::default(); 10];
            for (row, v) in table.iter_mut().zip(rows) {
                *row = BinCalibration {
                    peak: get(v, "peak")?,
                    second: get(v, "second")?,
                    start: get(v, "start")?,
                    mode: get(v, "mode")?,
                    coefficients: get(v, "coefficients")?,
                };
            }
            json!(pressure::index(
                get(q, "peak")?,
                get(q, "second")?,
                &p,
                &table
            )?)
        }
        "combine" => json!(pressure::combine(
            get(q, "initial")?,
            Digital {
                values: get(q, "values")?,
                bits: get(q, "bits")?,
                special: get(q, "special")?,
                enabled: get(q, "enabled")?,
                category: get(q, "category")?
            },
            f64::from_bits(get(q, "threshold")?)
        )),
        _ => return Err("unsupported operation".into()),
    })
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|a| a == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(_) => json!({"error":true}),
        };
        writeln!(out, "{result}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
