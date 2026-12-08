//! Bounded proximity/tool-switch test on a separate input seat; no HID access.
#[path = "common/uinput.rs"]
mod uinput;
use duo2_pen_core::linux_events::{Encoder, Sample};
use std::{process::Command, thread::sleep, time::Duration};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().len() != 1 {
        return Err("usage: pen-transport-check".into());
    }
    let mut dev = uinput::Device::create("Duo2 Rust isolated pen check", 0x045e, 0x0c20, [56, 60])?;
    let sysname = dev.sysname()?;
    if !Command::new("udevadm")
        .args(["settle", "--timeout=5"])
        .status()?
        .success()
    {
        return Err("udev did not settle".into());
    }
    let path = format!("/sys/devices/virtual/input/{sysname}");
    let properties = Command::new("udevadm")
        .args(["info", "-q", "property", "-p", &path])
        .output()?;
    if !properties.status.success()
        || !String::from_utf8(properties.stdout)?
            .lines()
            .any(|line| line == "ID_SEAT=seat-duo2-check")
    {
        return Err("Diagnostic seat isolation missing; refusing to emit".into());
    }
    println!("isolated pen: {sysname}");
    sleep(Duration::from_secs(2));
    let mut encoder = Encoder::default();
    let mut sample = Sample {
        proximity: true,
        contact: false,
        eraser: false,
        button: false,
        x: 4800,
        y: 3600,
        pressure: 32768,
        tilt_x: 0,
        tilt_y: 0,
        timestamp: 0,
    };
    for _ in 0..20 {
        // Repeated idle release, hover/contact, and tool switch while in range.
        dev.emit(&encoder.release())?;
        dev.emit(&encoder.release())?;
        for (eraser, contact) in [
            (false, false),
            (false, true),
            (false, false),
            (true, false),
            (true, true),
            (true, false),
        ] {
            sample.eraser = eraser;
            sample.contact = contact;
            sample.timestamp = sample.timestamp.wrapping_add(1);
            sample.x += 1;
            dev.emit(&encoder.update(&sample)?)?;
            sleep(Duration::from_millis(20));
        }
        dev.emit(&encoder.release())?;
        sleep(Duration::from_millis(20));
    }
    sleep(Duration::from_secs(1));
    println!("completed: 40 proximity cycles, 40 tip down/up pairs, 20 pen-to-eraser switches");
    Ok(())
}
