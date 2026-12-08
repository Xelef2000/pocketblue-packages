//! Bounded, read-only D6 shadow. No uinput, controller writes or service changes.
#[path = "support/shadow_profile.rs"]
mod profile;
use duo2_touch_core::{framing, independent::Independent, packet};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    fs::{self, OpenOptions},
    io::{self, Read},
    os::unix::fs::{FileTypeExt, OpenOptionsExt},
    path::Path,
    time::{Duration, Instant},
};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: touch-shadow HIDRAW PROFILE_DIRECTORY SECONDS".into());
    }
    let seconds: u64 = args[3].parse()?;
    if !(1..=60).contains(&seconds) {
        return Err("Duration must be 1..60 seconds".into());
    }
    let path = Path::new(&args[1]);
    let name = path
        .file_name()
        .and_then(|v| v.to_str())
        .ok_or("Invalid HID node")?;
    if path.parent() != Some(Path::new("/dev"))
        || !name.starts_with("hidraw")
        || name.len() == 6
        || !name[6..].bytes().all(|v| v.is_ascii_digit())
        || !path.metadata()?.file_type().is_char_device()
    {
        return Err("Expected /dev/hidrawN character device".into());
    }
    let sys = Path::new("/sys/class/hidraw").join(name).join("device");
    let uevent = fs::read_to_string(sys.join("uevent"))?;
    let id = uevent
        .lines()
        .find_map(|v| v.strip_prefix("HID_ID="))
        .ok_or("Missing HID identity")?;
    let fields: Vec<_> = id.split(':').collect();
    if fields.len() != 3
        || u32::from_str_radix(fields[1], 16)? != 0x045e
        || u32::from_str_radix(fields[2], 16)? != 0x0c1d
    {
        return Err("Not the Duo 2 D6".into());
    }
    let descriptor = fs::read(sys.join("report_descriptor"))?;
    if format!("{:x}", Sha256::digest(&descriptor))
        != "b81204bb34d6b66d8ba0158a45c39e8106d09c02e4ea743d81d96acdc3691970"
    {
        return Err("Unrecognized D6 report descriptor".into());
    }
    let lengths = framing::input_lengths(&descriptor)?;
    let mut pipeline = Independent::new([
        profile::load(Path::new(&args[2]))?,
        profile::load(Path::new(&args[2]))?,
    ])?;
    let mut input = OpenOptions::new()
        .read(true)
        .custom_flags(0x800)
        .open(path)?;
    let start = Instant::now();
    let mut buffer = [0; 65536];
    let (mut reads, mut frames, mut contacts, mut pen_context) = (0u64, 0u64, 0u64, 0u64);
    let mut digest = Sha256::new();
    println!(
        "{}",
        json!({"event":"started","emit":false,"seconds":seconds,"scope":"independent-receiver flat inactive-pen shadow; clean tracker state"})
    );
    while start.elapsed() < Duration::from_secs(seconds) {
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
        for (_, raw) in framing::split(&buffer[..n], &lengths)? {
            if packet::region(raw[0]).is_none() {
                continue;
            }
            let packet = packet::decode(raw).map_err(|e| format!("Touch decode: {e:?}"))?;
            println!(
                "{}",
                json!({"event":"packet","ns":start.elapsed().as_nanos(),"hex":raw.iter().map(|b|format!("{b:02x}")).collect::<String>()})
            );
            if packet
                .auxiliary
                .iter()
                .any(|a| matches!(a,packet::Auxiliary::NoisePen([_,p]) if *p!=0))
            {
                pen_context += 1;
            }
            if let Some((region, reports)) = pipeline.push(&packet)? {
                frames += 1;
                contacts += reports[0] as u64;
                digest.update(reports);
                println!(
                    "{}",
                    json!({"event":"output","region":region,"frame":frames,"count":reports[0],"reports":reports.iter().map(|b|format!("{b:02x}")).collect::<String>()})
                );
            }
        }
    }
    println!(
        "{}",
        json!({"event":"finished","reads":reads,"packets":pipeline.packets,"frames":frames,"contacts":contacts,"receiver_frames":pipeline.frames,"pen_context_packets":pen_context,"report_sha256":format!("{:x}",digest.finalize()),"elapsed_ms":start.elapsed().as_millis()})
    );
    Ok(())
}
