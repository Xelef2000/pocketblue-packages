//! Exercise the real kernel transport on a separate, non-desktop input seat.
#[path = "support/shadow_profile.rs"]
mod profile;
#[allow(dead_code)]
#[path = "support/uinput.rs"]
mod uinput;
use duo2_touch_core::{
    independent::Independent,
    linux_touch::{Contact, Encoder, Geometry},
    packet,
};
use std::{
    fs::File,
    io::{BufRead, BufReader},
    path::Path,
    thread::sleep,
    time::{Duration, Instant},
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 1 && args.len() != 3 {
        return Err("usage: touch-transport-check [PROFILE_DIRECTORY SHADOW_JSONL]".into());
    }
    let mut devices = [
        uinput::Device::create(
            "Duo2 Rust isolated touch check left",
            0x045e,
            0x0c1e,
            [16, 16],
        )?,
        uinput::Device::create(
            "Duo2 Rust isolated touch check right",
            0x045e,
            0x0c1f,
            [16, 16],
        )?,
    ];
    for device in &devices {
        device.verify_isolated()?;
    }
    println!(
        "isolated devices: {}, {}",
        devices[0].sysname()?,
        devices[1].sysname()?
    );
    sleep(Duration::from_secs(2));
    let mut encoders: [Encoder; 2] = Default::default();
    if args.len() == 3 {
        let mut pipeline = Independent::new([
            profile::load(Path::new(&args[1]))?,
            profile::load(Path::new(&args[1]))?,
        ])?;
        let geometry =
            Geometry::from_tracker(&pipeline.engines[0].profile.post.reports, [1343, 1891])?;
        let start = Instant::now();
        let mut counts = [0u64; 2];
        let mut last = [Duration::ZERO; 2];
        for line in BufReader::new(File::open(&args[2])?).lines() {
            let q: serde_json::Value = serde_json::from_str(&line?)?;
            if q["event"] != "packet" {
                continue;
            }
            let at = Duration::from_nanos(q["ns"].as_u64().ok_or("Missing timestamp")?);
            if at > Duration::from_secs(60) {
                return Err("Replay exceeds bounded duration".into());
            }
            if let Some(delay) = at.checked_sub(start.elapsed()) {
                sleep(delay);
            }
            // Match the live receiver-silence release before the next report.
            for region in 0..2 {
                if at.saturating_sub(last[region]) > Duration::from_millis(100) {
                    devices[1 - region].emit(&encoders[region].release()[1 - region])?;
                }
            }
            let hex = q["hex"].as_str().ok_or("Missing packet")?;
            if !hex.is_ascii() || hex.len() % 2 != 0 {
                return Err("Invalid hex".into());
            }
            let raw = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..i + 2], 16))
                .collect::<Result<Vec<_>, _>>()?;
            let packet = packet::decode(&raw).map_err(|e| format!("Decode: {e:?}"))?;
            if let Some((region, frame)) = pipeline.push(&packet)? {
                let contacts = geometry.contacts(&frame)?;
                if contacts.iter().any(|c| c.panel != 1 - region) {
                    return Err("Wrong receiver panel".into());
                }
                devices[1 - region].emit(&encoders[region].update(&contacts)?[1 - region])?;
                last[region] = at;
                counts[region] += 1;
            }
        }
        println!("replayed frames by receiver: {counts:?}");
    } else {
        let contact = |id, x, y| Contact {
            id,
            panel: 0,
            x,
            y,
            active: true,
        };
        for samples in [
            vec![contact(1, 0, 0)],
            vec![contact(1, 500, 700)],
            vec![contact(1, 1343, 1891)],
            vec![],
            vec![contact(2, 100, 200), contact(3, 1000, 1500)],
            vec![contact(3, 1100, 1600)],
            vec![],
        ] {
            devices[0].emit(&encoders[1].update(&samples)?[0])?;
            sleep(Duration::from_millis(100));
        }
    }
    for region in 0..2 {
        devices[1 - region].emit(&encoders[region].release()[1 - region])?;
    }
    sleep(Duration::from_secs(1));
    Ok(())
}
