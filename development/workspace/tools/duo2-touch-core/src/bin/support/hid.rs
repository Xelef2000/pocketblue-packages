//! Strict D6 transport identity checks shared by the bounded output trial.
use duo2_touch_core::framing;
use sha2::{Digest, Sha256};
use std::{
    fs,
    fs::{File, OpenOptions},
    os::unix::fs::{FileTypeExt, OpenOptionsExt},
    path::Path,
};
pub fn open(path: &Path, write: bool) -> Result<(File, [usize; 256]), Box<dyn std::error::Error>> {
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
    let file = OpenOptions::new()
        .read(true)
        .write(write)
        .custom_flags(0x800)
        .open(path)?;
    Ok((file, lengths))
}
