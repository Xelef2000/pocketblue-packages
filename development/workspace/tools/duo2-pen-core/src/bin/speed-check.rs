//! Offline ABI snapshot adapter around the typed speed estimator.
use duo2_pen_core::speed::{Estimator, Input, Profile, Sample};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
type E = Box<dyn std::error::Error>;
fn word(b: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(b[at..at + 4].try_into().expect("validated snapshot size"))
}
fn put(b: &mut [u8], at: usize, v: f32) {
    b[at..at + 4].copy_from_slice(&v.to_le_bytes());
}
fn f(v: &Value) -> Result<f32, E> {
    Ok(f32::from_bits(serde_json::from_value(v.clone())?))
}
fn fs(v: &Value) -> Result<Vec<f32>, E> {
    v.as_array()
        .ok_or("expected words")?
        .iter()
        .map(f)
        .collect()
}
fn run(q: &Value) -> Result<Value, E> {
    let p = &q["profile"];
    let profile = Profile {
        noise_a: f(&p["noise_a"])?,
        noise_b: f(&p["noise_b"])?,
        min_time: f(&p["min_time"])?,
        max_time: f(&p["max_time"])?,
        position_noise: f(&p["position_noise"])?,
        min_position_noise: f(&p["min_position_noise"])?,
        hysteresis: f(&p["hysteresis"])?,
        max_speed: f(&p["max_speed"])?,
        inverse_max: f(&p["inverse_max"])?,
        data_count: serde_json::from_value(p["data_count"].clone())?,
        speed_count: serde_json::from_value(p["speed_count"].clone())?,
        weights: fs(&p["weights"])?,
    };
    let mut data: Vec<u8> = serde_json::from_value(q["data"].clone())?;
    if data.len() != 0x98 {
        return Err("expected 152-byte state".into());
    }
    let mut s = Estimator::new(profile, data[0] == 1)?;
    s.stopped = data[0x38] != 0;
    s.frequency = f32::from_bits(word(&data, 0x3c));
    s.speed = f32::from_bits(word(&data, 0x70));
    s.selected = std::array::from_fn(|i| f32::from_bits(word(&data, 0x74 + 4 * i)));
    s.raw_speed = f32::from_bits(word(&data, 0x84));
    s.smooth = f32::from_bits(word(&data, 0x88));
    s.updated = data[0x8c] != 0;
    s.threshold = f32::from_bits(word(&data, 0x90));
    for row in q["history"].as_array().ok_or("missing history")? {
        s.history.push(Sample {
            position: [
                serde_json::from_value(row[0].clone())?,
                serde_json::from_value(row[1].clone())?,
            ],
            noise: [f(&row[2])?, f(&row[3])?],
            timestamp: serde_json::from_value(row[4].clone())?,
        });
    }
    s.speeds = fs(&q["speeds"])?;
    s.times = fs(&q["times"])?;
    for row in q["features"].as_array().ok_or("missing features")? {
        s.features.push(
            fs(row)?
                .try_into()
                .map_err(|_| "expected four feature words")?,
        );
    }
    let mut outputs = Vec::new();
    for source in q["sources"].as_array().ok_or("missing sources")? {
        let b: Vec<u8> = serde_json::from_value(source.clone())?;
        if b.len() != 0xc0 {
            return Err("expected 192-byte source".into());
        }
        let result = s.update(Input {
            state: b[4],
            kind: word(&b, 0x10),
            mode: word(&b, 0x20),
            category: word(&b, 0x28),
            suppressed: b[0x34] != 0,
            position: [word(&b, 0x5c) as i32, word(&b, 0x60) as i32],
            noise: [
                f32::from_bits(word(&b, 0x40)),
                f32::from_bits(word(&b, 0x44)),
            ],
            timestamp: word(&b, 0x50) as i32,
            frequency: f32::from_bits(word(&b, 0xbc)),
        })?;
        data[0x38] = u8::from(s.stopped);
        data[0x8c] = u8::from(s.updated);
        put(&mut data, 0x3c, s.frequency);
        put(&mut data, 0x70, s.speed);
        for (i, v) in s.selected.iter().enumerate() {
            put(&mut data, 0x74 + 4 * i, *v);
        }
        put(&mut data, 0x84, s.raw_speed);
        put(&mut data, 0x88, s.smooth);
        put(&mut data, 0x90, s.threshold);
        outputs.push(json!({"result":result,"data":data,"history":s.history.iter().map(|h|json!([h.position[0],h.position[1],h.noise[0].to_bits(),h.noise[1].to_bits(),h.timestamp])).collect::<Vec<_>>(),"speeds":s.speeds.iter().map(|v|v.to_bits()).collect::<Vec<_>>(),"times":s.times.iter().map(|v|v.to_bits()).collect::<Vec<_>>(),"features":s.features.iter().map(|r|r.map(f32::to_bits)).collect::<Vec<_>>()}));
    }
    Ok(json!(outputs))
}
fn main() -> Result<(), E> {
    let stream = std::env::args().any(|a| a == "--stream");
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let q: Value = serde_json::from_str(&line?)?;
        let result = match run(&q) {
            Ok(v) => json!({"ok":v}),
            Err(e) => json!({"error":e.to_string()}),
        };
        writeln!(out, "{result}")?;
        if stream {
            out.flush()?;
        }
    }
    Ok(())
}
