//! Bounded visible-input trial. The external launcher owns service rollback.
#[path = "support/hid.rs"]
mod hid;
#[path = "support/shadow_profile.rs"]
mod profile;
#[path = "support/service_watch.rs"]
mod service_watch;
#[path = "support/uinput.rs"]
mod uinput;
use duo2_touch_core::{
    framing,
    independent::Independent,
    linux_touch::{Encoder, Geometry},
    packet,
    pen_gate::PenGate,
};
use serde_json::json;
use std::{
    fs::{OpenOptions, TryLockError},
    io::{self, Read},
    os::unix::fs::OpenOptionsExt,
    path::Path,
    time::{Duration, Instant},
};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let startup = Instant::now();
    // Opt-in timing experiment; validate before opening or writing the controller.
    let arm_setting = std::env::var("DUO2_EXPERIMENTAL_TOUCH_ARM_MS").ok();
    let arm_delay = uinput::touch_arm_delay(arm_setting.as_deref())?;
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 5
        || !matches!(
            args[3].as_str(),
            "--emit-trial" | "--isolated-shadow" | "--check" | "--daemon"
        )
    {
        return Err("usage: touch-trial HIDRAW PROFILE_DIRECTORY {--emit-trial|--isolated-shadow|--check} SECONDS, or --daemon 0".into());
    }
    let isolated = args[3] == "--isolated-shadow";
    let daemon = args[3] == "--daemon";
    let emitting = args[3] == "--emit-trial" || daemon;
    let pen_unit = if daemon {
        "duo2-rust-pen.service"
    } else {
        "iptsd-duo2@pen.service"
    };
    let seconds: u64 = args[4].parse()?;
    if (daemon && seconds != 0) || (!daemon && !(10..=120).contains(&seconds)) {
        return Err("Trial duration must be 10..120 seconds".into());
    }
    // Claim controller/output ownership before opening HID or creating uinput.
    // Read-only and isolated diagnostics do not displace the active workers.
    let _owner = if emitting {
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .open("/run/duo2-rust-touch.lock")?;
        lock.try_lock()
            .map_err(|_| "Another Rust touch emitter owns the controller")?;
        for worker in ["left", "right"] {
            let state = std::process::Command::new("/usr/bin/systemctl")
                .args([
                    "show",
                    "--property=ActiveState",
                    "--value",
                    &format!("iptsd-duo2@{worker}.service"),
                ])
                .output()?;
            if !state.status.success()
                || !matches!(
                    String::from_utf8(state.stdout)?.trim(),
                    "inactive" | "failed"
                )
            {
                return Err("Original touch worker still active; refusing competing output".into());
            }
        }
        if !std::process::Command::new("/usr/bin/systemctl")
            .args(["is-active", "--quiet", pen_unit])
            .status()?
            .success()
        {
            return Err("Pen service must be active before touch emission".into());
        }
        Some(lock)
    } else {
        None
    };
    let (mut input, lengths) = hid::open(Path::new(&args[1]), emitting)?;
    let new = || -> Result<Independent, Box<dyn std::error::Error>> {
        Ok(Independent::new([
            profile::load(Path::new(&args[2]))?,
            profile::load(Path::new(&args[2]))?,
        ])?)
    };
    let mut pipeline = new()?;
    let geometry = Geometry::from_tracker(&pipeline.engines[0].profile.post.reports, [1343, 1891])?;
    let pen = OpenOptions::new()
        .read(true)
        .write(true)
        .open("/run/iptsd-duo2-pen.lock")?;
    if args[3] == "--check" {
        println!(
            "{}",
            json!({"event":"validated","emit":false,"controller_writes":false})
        );
        return Ok(());
    }
    let mut devices = [
        uinput::Device::create(
            if isolated {
                "Duo2 Rust isolated touch check left"
            } else {
                "IPTSD Virtual Microsoft D6 left touchscreen 045E:0C1E"
            },
            0x045e,
            0x0c1e,
            [16, 16],
        )?,
        uinput::Device::create(
            if isolated {
                "Duo2 Rust isolated touch check right"
            } else {
                "IPTSD Virtual Microsoft D6 right touchscreen 045E:0C1F"
            },
            0x045e,
            0x0c1f,
            [16, 16],
        )?,
    ];
    if isolated {
        for device in &devices {
            device.verify_isolated()?;
        }
    } else {
        uinput::enable_touch(&input, arm_delay)?;
    }
    let mut encoders: [Encoder; 2] = Default::default();
    let mut active = [false; 2];
    let mut last = [Instant::now(); 2];
    let start = Instant::now();
    let mut gate = PenGate::default();
    let mut buffer = [0; 65536];
    let mut reports = [0u64; 2];
    let mut contacts = [0u64; 2];
    let mut timeouts = [0u64; 2];
    let mut receiver_resets = [0u64; 2];
    let mut pen_frames_skipped = 0u64;
    let mut log = Instant::now();
    let mut pen_service = service_watch::ServiceWatch::new(pen_unit);
    println!(
        "{}",
        json!({"event":"started","emit":true,"isolated":isolated,"controller_writes":!isolated,"seconds":seconds,"devices":[devices[0].sysname()?,devices[1].sysname()?],"startup_ms":startup.elapsed().as_millis(),"arm_delay_ms":if isolated {0} else {arm_delay.as_millis()},"scope":"flat independent heat, pen proximity blocks touch"})
    );
    let mut service_ready = true;
    while daemon || start.elapsed() < Duration::from_secs(seconds) {
        let ready = pen_service.poll()?;
        if ready != service_ready {
            pipeline = new()?;
            service_ready = ready;
        }
        if log.elapsed() > Duration::from_secs(5) {
            println!(
                "{}",
                json!({"event":"progress","reports":reports,"contacts":contacts,"timeouts":timeouts,"receiver_resets":receiver_resets,"pen_frames_skipped":pen_frames_skipped,"pen_blocked":gate.blocked(),"elapsed_ms":start.elapsed().as_millis()})
            );
            log = Instant::now();
        }
        let pen_active = match pen.try_lock() {
            Ok(()) => {
                pen.unlock()?;
                false
            }
            Err(TryLockError::WouldBlock) => true,
            Err(e) => return Err(e.to_string().into()),
        };
        gate.set_lock(pen_active);
        if gate.take_reset() {
            pipeline = new()?;
        }
        let blocked = gate.blocked() || !service_ready;
        for region in 0..2 {
            if active[region] && blocked {
                devices[1 - region].emit(&encoders[region].release()[1 - region])?;
                active[region] = false;
            }
        }
        let n = match input.read(&mut buffer) {
            Ok(0) => return Err("D6 disconnected".into()),
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                // Drain queued input before deciding a receiver is stale. A
                // scheduling delay must not release a contact with data waiting.
                for region in 0..2 {
                    if active[region] && last[region].elapsed() > Duration::from_millis(100) {
                        println!(
                            "{}",
                            json!({"event":"contact_timeout","region":region,"idle_ms":last[region].elapsed().as_millis(),"elapsed_ms":start.elapsed().as_millis()})
                        );
                        devices[1 - region].emit(&encoders[region].release()[1 - region])?;
                        active[region] = false;
                        timeouts[region] += 1;
                    }
                }
                std::thread::sleep(Duration::from_millis(2));
                continue;
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        };
        for (_, raw) in framing::split(&buffer[..n], &lengths)? {
            if packet::region(raw[0]).is_none() {
                continue;
            }
            let packet = match packet::decode_for_touch(raw) {
                Ok(Some(packet)) => packet,
                Ok(None) => {
                    pen_frames_skipped += 1;
                    continue;
                }
                Err(error) => {
                    eprintln!(
                        "{}",
                        json!({"event":"packet_error","error":format!("{error:?}"),"report_id":raw[0],"length":raw.len(),"prefix":&raw[..raw.len().min(64)],"isolated_frame_hex":if isolated {Some(raw.iter().map(|b|format!("{b:02x}")).collect::<String>())} else {None}})
                    );
                    return Err(format!("Touch packet: {error:?}").into());
                }
            };
            // Observe status even while blocked, so explicit clear reports are
            // not discarded. Each receiver retains its own last status.
            gate.observe(&packet)?;
            if gate.blocked() || !service_ready {
                for region in 0..2 {
                    if active[region] {
                        devices[1 - region].emit(&encoders[region].release()[1 - region])?;
                        active[region] = false;
                    }
                }
                continue;
            }
            if gate.take_reset() {
                pipeline = new()?;
            }
            if packet
                .auxiliary
                .iter()
                .any(|a| matches!(a, packet::Auxiliary::FirmwareBlobs(_)))
            {
                return Err("Firmware-only live coordinates require further validation".into());
            }
            if let Some((region, frame)) = pipeline.push(&packet)? {
                let samples = geometry.contacts(&frame)?;
                let (events, rejected) = encoders[region].update_independent(&samples, region)?;
                devices[1 - region].emit(&events)?;
                if rejected {
                    // Preserve the other receiver's tracker and held contacts.
                    let mut fresh = new()?;
                    std::mem::swap(&mut pipeline.engines[region], &mut fresh.engines[region]);
                    active[region] = false;
                    last[region] = Instant::now();
                    receiver_resets[region] += 1;
                    eprintln!(
                        "{}",
                        json!({"event":"receiver_surface_reset","region":region,
                        "count":receiver_resets[region],"contacts":samples.len(),
                        "wrong_panel_active":samples.iter().filter(|c| c.panel != 1-region && c.active).count(),
                        "wrong_panel_inactive":samples.iter().filter(|c| c.panel != 1-region && !c.active).count()})
                    );
                    continue;
                }
                active[region] = samples.iter().any(|c| c.active);
                last[region] = Instant::now();
                reports[region] += 1;
                contacts[region] += samples.iter().filter(|c| c.active).count() as u64;
            }
        }
    }
    for region in 0..2 {
        devices[1 - region].emit(&encoders[region].release()[1 - region])?;
    }
    println!(
        "{}",
        json!({"event":"finished","reports":reports,"contacts":contacts,"timeouts":timeouts,"pen_frames_skipped":pen_frames_skipped})
    );
    Ok(())
}
