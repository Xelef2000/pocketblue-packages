//! Linux transport for the persistent native pen pipeline. No controller writes.
#[path = "common/uinput.rs"]
mod uinput;
use duo2_pen_core::recent::Providers;
use duo2_pen_core::{
    calibration_bundle::Bundle,
    framing,
    linux_events::Encoder,
    linux_pen,
    native_pipeline::{Host, Pipeline},
    recent,
};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    os::unix::fs::{FileTypeExt, OpenOptionsExt},
    path::{Path, PathBuf},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
struct LinuxHost {
    random: File,
    history: Option<PathBuf>,
    writes: u64,
}
impl recent::Providers for LinuxHost {
    fn time(&mut self) -> Result<i64, String> {
        Ok(SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|e| e.to_string())?
            .as_secs() as i64)
    }
    fn random_available(&self) -> bool {
        true
    }
    fn seed(&mut self, _: u32) -> Result<(), String> {
        Ok(())
    }
    fn random(&mut self) -> Result<i32, String> {
        let mut b = [0; 4];
        self.random.read_exact(&mut b).map_err(|e| e.to_string())?;
        Ok(i32::from_ne_bytes(b) & i32::MAX)
    }
}
fn validate_history(b: &[u8]) -> Result<(), String> {
    if b.len() != 241
        || b[..4] != 0x4157u32.to_le_bytes()
        || b[4..6] != 2u16.to_le_bytes()
        || b[6] > 8
        || b[7] > 7
        || b[8] > 7
    {
        return Err("invalid retained pen history".into());
    }
    Ok(())
}
impl Host for LinuxHost {
    fn persist_history(&mut self, b: &[u8; 241]) -> Result<(), String> {
        validate_history(b)?;
        if let Some(path) = &self.history {
            let temp = path.with_extension("new");
            let mut file = OpenOptions::new()
                .write(true)
                .create(true)
                .truncate(true)
                .mode(0o600)
                .open(&temp)
                .map_err(|e| e.to_string())?;
            file.write_all(b)
                .and_then(|()| file.sync_all())
                .map_err(|e| e.to_string())?;
            fs::rename(temp, path).map_err(|e| e.to_string())?;
        }
        self.writes += 1;
        Ok(())
    }
}
fn word(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(b[o..o + 4].try_into().unwrap())
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 4 {
        return Err(
            "usage: pen-daemon HIDRAW CALIBRATION (--shadow SECONDS | --emit STATE_DIRECTORY)"
                .into(),
        );
    }
    let emit = args[3] == "--emit";
    let seconds = if args[3] == "--shadow" {
        let n: u64 = args.get(4).ok_or("missing duration")?.parse()?;
        if !(1..=60).contains(&n) {
            return Err("shadow duration must be 1..60".into());
        }
        n
    } else if emit {
        0
    } else {
        return Err("unknown daemon mode".into());
    };
    let path = Path::new(&args[1]);
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .ok_or("invalid HID node")?;
    if path.parent() != Some(Path::new("/dev"))
        || !name.starts_with("hidraw")
        || name.len() == 6
        || !name[6..].bytes().all(|x| x.is_ascii_digit())
        || !path.metadata()?.file_type().is_char_device()
    {
        return Err("expected /dev/hidrawN character device".into());
    }
    let sys = Path::new("/sys/class/hidraw").join(name).join("device");
    let uevent = fs::read_to_string(sys.join("uevent"))?;
    let id = uevent
        .lines()
        .find_map(|s| s.strip_prefix("HID_ID="))
        .ok_or("missing HID identity")?;
    let parts: Vec<_> = id.split(':').collect();
    if parts.len() != 3
        || u32::from_str_radix(parts[1], 16)? != 0x045e
        || u32::from_str_radix(parts[2], 16)? != 0x0c1d
    {
        return Err("not the Duo 2 D6".into());
    }
    let descriptor = fs::read(sys.join("report_descriptor"))?;
    let lengths = framing::input_lengths(&descriptor)?;
    let start = Instant::now();
    let make_core = || -> Result<_, String> {
        let bundle = Bundle::load(Path::new(&args[2]))?;
        if bundle.manifest["descriptor_sha256"] != format!("{:x}", Sha256::digest(&descriptor)) {
            return Err("D6 descriptor differs from calibration layout".into());
        }
        if !bundle.manifest["position_seed"].is_null()
            || !bundle.manifest["captured_voltage_seed"].is_null()
            || !bundle.manifest["voltage_snapshot"].is_null()
        {
            return Err("live runtime rejects recording-specific warm-state seeds".into());
        }
        Pipeline::new(bundle, move || {
            i64::try_from(start.elapsed().as_nanos()).map_err(|_| "monotonic clock overflow".into())
        })
    };
    let mut cores = [make_core()?, make_core()?];
    let view = duo2_pen_core::calibration_memory::View {
        memory: &cores[0].bundle.memory,
        overlays: Vec::new(),
    };
    let configuration = view.u64(view.u64(0xc2df90)?)?;
    let panel_width = view.u32(
        configuration
            .checked_add(0x68)
            .ok_or("panel extent overflow")?,
    )?;
    let state_dir = if emit {
        let dir = PathBuf::from(args.get(4).ok_or("missing state directory")?);
        fs::create_dir_all(&dir)?;
        Some(dir)
    } else {
        None
    };
    let _owner_lock = if emit {
        let f = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .open("/run/duo2-rust-pen.lock")?;
        f.try_lock()?;
        Some(f)
    } else {
        None
    };
    let mut hosts = [
        LinuxHost {
            random: File::open("/dev/urandom")?,
            history: state_dir.as_ref().map(|d| d.join("left.bin")),
            writes: 0,
        },
        LinuxHost {
            random: File::open("/dev/urandom")?,
            history: state_dir.as_ref().map(|d| d.join("right.bin")),
            writes: 0,
        },
    ];
    for (core, host) in cores.iter_mut().zip(&hosts) {
        if let Some(p) = &host.history {
            match fs::read(p) {
                Ok(b) => {
                    validate_history(&b)?;
                    core.manager.history[0x40..0x131].copy_from_slice(&b);
                }
                Err(e) if e.kind() == io::ErrorKind::NotFound => {}
                Err(e) => return Err(e.into()),
            }
        }
    }
    let mut output = if emit {
        Some(uinput::Device::create(
            "IPTSD Virtual Microsoft Surface Duo 2 Pen 045E:0C20",
            0x045e,
            0x0c20,
            [56, 60],
        )?)
    } else {
        None
    };
    let proximity = if emit {
        Some(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .mode(0o644)
                .open("/run/iptsd-duo2-pen.lock")?,
        )
    } else {
        None
    };
    let mut encoder = Encoder::default();
    let mut owner = linux_pen::Owner::default();
    let mut active = false;
    let mut last_output = Instant::now();
    let mut input = OpenOptions::new()
        .read(true)
        .custom_flags(0x800)
        .open(path)?;
    let mut buffer = [0; 65536];
    let mut counts = [0u64; 2];
    let mut reports = [0u64; 2];
    let mut contacts = [0u64; 2];
    let mut emitted = 0u64;
    let mut reads = 0u64;
    let mut touch_skipped = 0u64;
    let mut last_log = Instant::now();
    println!(
        "{}",
        json!({"event":"started","emit":emit,"hid":args[1],"uinput":output.as_ref().map(|d|d.sysname()).transpose()?,"startup_ms":start.elapsed().as_millis()})
    );
    let running = Instant::now();
    loop {
        if seconds != 0 && running.elapsed() >= Duration::from_secs(seconds) {
            break;
        }
        if active && last_output.elapsed() > Duration::from_millis(100) {
            if let Some(dev) = &mut output {
                dev.emit(&encoder.release())?;
            }
            if let Some(lock) = &proximity {
                lock.unlock()?;
            }
            owner.clear();
            active = false;
        }
        let n = match input.read(&mut buffer) {
            Ok(0) => return Err("D6 disconnected".into()),
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                std::thread::sleep(Duration::from_millis(2));
                continue;
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        };
        reads += 1;
        for (_, frame) in framing::split(&buffer[..n], &lengths)? {
            if framing::is_heat_touch(frame) {
                touch_skipped += 1;
                continue;
            }
            let (panel, id) = match frame[0] {
                0x3d => (0, 0x0b),
                0x3f => (0, 0x0d),
                0x4c => (0, 0x1a),
                0x0b | 0x0d | 0x1a => (1, frame[0]),
                _ => continue,
            };
            let mut frame = frame.to_vec();
            frame[0] = id;
            counts[panel] += 1;
            // Bounded shadow runs retain normalized receiver frames for offline
            // diagnosis. Never add raw-frame logging to the live input path.
            if !emit {
                let bytes: String = frame.iter().map(|b| format!("{b:02x}")).collect();
                println!(
                    "{}",
                    json!({"event":"frame","panel":panel,"seq":counts[panel],"timestamp_ns":start.elapsed().as_nanos(),"wall_seconds":hosts[panel].time()?,"bytes":bytes})
                );
            }
            let windows = cores[panel]
                .frame(&frame, &mut hosts[panel])
                .map_err(|error| {
                    eprintln!("{}", json!({"event":"pipeline_error","panel":panel,"frames":counts,"reports":reports,"touch_skipped":touch_skipped,"report_id":id,"frame_length":frame.len(),"envelope_header":&frame[..frame.len().min(17)],"error":error}));
                    error
                })?
                .ok_or("receiver frame rejected")?;
            let m = &cores[panel].manager.window.manager;
            let dimensions = [word(m, 0x150), word(m, 0x154)];
            let strength = f64::from(word(m, 0x1c58).min(word(m, 0x1c60)));
            let now = i64::try_from(start.elapsed().as_millis())?;
            for w in windows {
                for report in w.reports {
                    let sample = linux_pen::sample_tiled(&report, dimensions, panel_width)?;
                    reports[panel] += 1;
                    contacts[panel] += u64::from(sample.contact);
                    let decision = owner.update(panel, sample.proximity, strength, now)?;
                    if decision.release {
                        if let Some(dev) = &mut output {
                            dev.emit(&encoder.release())?;
                        }
                        if let Some(lock) = &proximity {
                            lock.unlock()?;
                        }
                        active = false;
                    }
                    if decision.emit {
                        let events = encoder.update(&sample)?;
                        if let Some(lock) = &proximity {
                            if !active {
                                lock.lock()?;
                            }
                        }
                        if let Some(dev) = &mut output {
                            dev.emit(&events)?;
                        }
                        active = sample.proximity;
                        last_output = Instant::now();
                        emitted += 1;
                    }
                }
            }
        }
        if last_log.elapsed() > Duration::from_secs(5) {
            println!(
                "{}",
                json!({"event":"progress","touch_skipped":touch_skipped,"reads":reads,"frames":counts,"reports":reports,"contacts":contacts,"selected_reports":emitted,"elapsed_ms":running.elapsed().as_millis()})
            );
            last_log = Instant::now();
        }
    }
    if let Some(dev) = &mut output {
        dev.emit(&encoder.release())?;
    }
    if let Some(lock) = &proximity {
        lock.unlock()?;
    }
    println!(
        "{}",
        json!({"event":"finished","touch_skipped":touch_skipped,"reads":reads,"frames":counts,"reports":reports,"contacts":contacts,"selected_reports":emitted,"elapsed_ms":running.elapsed().as_millis()})
    );
    Ok(())
}
