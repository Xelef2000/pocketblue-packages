//! Bounded Linux HID observer. Opens the D6 read-only; no ioctls or uinput.
#![forbid(unsafe_code)]
use duo2_pen_core::framing;
use serde_json::json;
use std::{
    collections::BTreeMap,
    fs::{self, OpenOptions},
    io::{self, Read, Write},
    os::unix::fs::{FileTypeExt, OpenOptionsExt},
    path::Path,
    time::{Duration, Instant},
};
type E = Box<dyn std::error::Error>;
fn hex(data: &[u8]) -> String {
    const H: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(data.len() * 2);
    for b in data {
        out.push(H[usize::from(b >> 4)] as char);
        out.push(H[usize::from(b & 15)] as char);
    }
    out
}
fn main() -> Result<(), E> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: pen-observe /dev/hidrawN NEW_OUTPUT.jsonl SECONDS(1..60)".into());
    }
    let path = Path::new(&args[1]);
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .ok_or("invalid node")?;
    if path.parent() != Some(Path::new("/dev"))
        || !name.starts_with("hidraw")
        || name[6..].is_empty()
        || !name[6..].bytes().all(|b| b.is_ascii_digit())
        || !path.metadata()?.file_type().is_char_device()
    {
        return Err("expected /dev/hidrawN character device".into());
    }
    let seconds: u64 = args[3].parse()?;
    if !(1..=60).contains(&seconds) {
        return Err("duration outside bound".into());
    }
    let sys = Path::new("/sys/class/hidraw").join(name).join("device");
    let uevent = fs::read_to_string(sys.join("uevent"))?;
    let identity = uevent
        .lines()
        .find_map(|s| s.strip_prefix("HID_ID="))
        .ok_or("missing HID identity")?;
    let parts: Vec<_> = identity.split(':').collect();
    if parts.len() != 3
        || u32::from_str_radix(parts[1], 16)? != 0x045e
        || u32::from_str_radix(parts[2], 16)? != 0x0c1d
    {
        return Err("not the Duo 2 D6".into());
    }
    let descriptor = fs::read(sys.join("report_descriptor"))?;
    let lengths = framing::input_lengths(&descriptor)?;
    // Linux O_NONBLOCK is 0x800 on the supported x86_64 and aarch64 targets.
    let mut input = OpenOptions::new()
        .read(true)
        .custom_flags(0x800)
        .open(path)?;
    let file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&args[2])?;
    let mut output = io::BufWriter::new(file);
    writeln!(
        output,
        "{}",
        json!({"kind":"metadata","scope":"read-only HID framing; no event injection or controller configuration","identity":identity,"descriptor_hex":hex(&descriptor),"duration_seconds":seconds})
    )?;
    output.flush()?;
    let start = Instant::now();
    let mut buffer = [0_u8; 65536];
    let (mut reads, mut bytes, mut pen_frames) = (0_u64, 0_usize, 0_u64);
    let mut ids = BTreeMap::<u8, u64>::new();
    let mut sections = BTreeMap::<u8, u64>::new();
    let mut errors = Vec::new();
    let mut limit = false;
    while start.elapsed() < Duration::from_secs(seconds) {
        let n = match input.read(&mut buffer) {
            Ok(0) => return Err("HID device closed".into()),
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                std::thread::sleep(Duration::from_millis(2));
                continue;
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        };
        reads += 1;
        bytes += n;
        writeln!(
            output,
            "{}",
            json!({"kind":"hid","seq":reads,"elapsed_ns":start.elapsed().as_nanos(),"hex":hex(&buffer[..n])})
        )?;
        let result = (|| -> Result<(), String> {
            for (_, frame) in framing::split(&buffer[..n], &lengths)? {
                *ids.entry(frame[0]).or_default() += 1;
                if matches!(frame[0], 0x0b | 0x0d | 0x1a | 0x3d | 0x3f | 0x4c)
                    && !framing::is_heat_touch(frame)
                {
                    pen_frames += 1;
                    for (kind, _) in framing::section_headers(framing::pen_payload(frame)?)? {
                        *sections.entry(kind).or_default() += 1;
                    }
                }
            }
            Ok(())
        })();
        if let Err(e) = result {
            if errors.len() < 32 {
                errors.push(json!({"read":reads,"error":e}));
            }
        }
        if bytes >= 64 * 1024 * 1024 {
            limit = true;
            break;
        }
    }
    let summary = json!({"kind":"end","reads":reads,"bytes":bytes,"pen_frames":pen_frames,"report_ids":ids,"section_types":sections,"errors":errors,"size_limit":limit,"elapsed_ms":start.elapsed().as_millis(),"limitation":"framing checks do not establish lossless delivery, Android parity or a complete Rust input driver"});
    writeln!(output, "{summary}")?;
    output.flush()?;
    println!("{summary}");
    Ok(())
}
