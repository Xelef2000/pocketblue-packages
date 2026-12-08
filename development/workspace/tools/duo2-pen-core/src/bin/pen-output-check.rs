//! Creates a short-lived test tablet and verifies its metadata. No contact events.
#[path = "common/uinput.rs"]
mod uinput;
use duo2_pen_core::linux_events::Encoder;
use std::{fs, time::Duration};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args()
        .collect::<Vec<_>>()
        .as_slice()
        .get(1)
        .map(String::as_str)
        != Some("--metadata-only")
    {
        return Err("usage: pen-output-check --metadata-only".into());
    }
    let mut dev = uinput::Device::create("Duo2 Rust pen output self-test", 0, 0, [56, 60])?;
    let sysname = dev.sysname()?;
    if !sysname.starts_with("input") || !sysname[5..].bytes().all(|v| v.is_ascii_digit()) {
        return Err("unexpected uinput sysname".into());
    }
    let path = std::path::Path::new("/sys/devices/virtual/input").join(&sysname);
    for _ in 0..50 {
        if path.join("name").exists() {
            break;
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    let name = fs::read_to_string(path.join("name"))?;
    if name.trim() != "Duo2 Rust pen output self-test" {
        return Err("uinput metadata mismatch".into());
    }
    dev.emit(&Encoder::default().release())?;
    println!(
        "{}",
        serde_json::json!({"sysname":sysname,"name":name.trim(),"scope":"metadata and release events only","capabilities_abs":fs::read_to_string(path.join("capabilities/abs"))?.trim(),"capabilities_key":fs::read_to_string(path.join("capabilities/key"))?.trim()})
    );
    drop(dev);
    if path.exists() {
        for _ in 0..50 {
            if !path.exists() {
                break;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
    }
    if path.exists() {
        return Err("test device still exists after destroy".into());
    }
    Ok(())
}
