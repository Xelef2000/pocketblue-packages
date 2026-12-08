//! Linux 64-bit uinput transport. Unsafe code is confined to ioctl calls.
use duo2_touch_core::linux_touch::Event;
use std::{
    fs::{File, OpenOptions},
    io::{self, Write},
    os::{
        fd::AsRawFd,
        raw::{c_int, c_ulong},
    },
    path::Path,
};
#[cfg(not(all(target_os = "linux", target_pointer_width = "64")))]
compile_error!("uinput transport currently supports 64-bit Linux only");
unsafe extern "C" {
    fn ioctl(fd: c_int, request: c_ulong, ...) -> c_int;
}
fn checked(value: c_int) -> io::Result<()> {
    if value < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(())
    }
}
fn bit(file: &File, request: c_ulong, value: c_int) -> io::Result<()> {
    // SAFETY: these uinput requests take an integer value; file remains open.
    checked(unsafe { ioctl(file.as_raw_fd(), request, value) })
}
fn buffer(file: &File, request: c_ulong, value: &mut [u8]) -> io::Result<()> {
    // SAFETY: each caller supplies the kernel ABI's exact buffer size. ioctl is
    // synchronous and cannot retain this pointer after returning.
    checked(unsafe { ioctl(file.as_raw_fd(), request, value.as_mut_ptr()) })
}
pub struct Device {
    file: File,
    created: bool,
}
impl Device {
    pub fn create(name: &str, vendor: u16, product: u16, resolution: [i32; 2]) -> io::Result<Self> {
        if name.len() > 79 || name.as_bytes().contains(&0) || resolution.iter().any(|v| *v <= 0) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "invalid touch device metadata",
            ));
        }
        let file = OpenOptions::new()
            .write(true)
            .open(Path::new("/dev/uinput"))?;
        let mut device = Self {
            file,
            created: false,
        };
        for value in [1, 3] {
            bit(&device.file, 0x40045564, value)?;
        }
        bit(&device.file, 0x40045565, 330)?;
        bit(&device.file, 0x4004556e, 1)?;
        let mut setup = [0_u8; 92];
        for (i, v) in [6, vendor, product, 0].iter().enumerate() {
            setup[i * 2..i * 2 + 2].copy_from_slice(&v.to_ne_bytes());
        }
        setup[8..8 + name.len()].copy_from_slice(name.as_bytes());
        buffer(&device.file, 0x405c5503, &mut setup)?;
        for (axis, min, max, res) in [
            (0, 0, 1343, resolution[0]),
            (1, 0, 1891, resolution[1]),
            (0x2f, 0, 9, 0),
            (0x35, 0, 1343, resolution[0]),
            (0x36, 0, 1891, resolution[1]),
            (0x39, 0, 65535, 0),
        ] {
            let mut setup = [0_u8; 28];
            setup[..2].copy_from_slice(&(axis as u16).to_ne_bytes());
            for (i, v) in [0_i32, min, max, 0, 0, res].iter().enumerate() {
                setup[4 + i * 4..8 + i * 4].copy_from_slice(&v.to_ne_bytes());
            }
            buffer(&device.file, 0x401c5504, &mut setup)?;
        }
        bit(&device.file, 0x5501, 0)?;
        device.created = true;
        Ok(device)
    }
    pub fn sysname(&self) -> io::Result<String> {
        let mut data = [0; 64];
        buffer(&self.file, 0x8040552c, &mut data)?;
        let end = data.iter().position(|v| *v == 0).unwrap_or(data.len());
        String::from_utf8(data[..end].to_vec())
            .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))
    }
    pub fn emit(&mut self, events: &[Event]) -> io::Result<()> {
        let mut data = vec![0_u8; events.len() * 24];
        for (i, e) in events.iter().enumerate() {
            let o = i * 24;
            data[o + 16..o + 18].copy_from_slice(&e.kind.to_ne_bytes());
            data[o + 18..o + 20].copy_from_slice(&e.code.to_ne_bytes());
            data[o + 20..o + 24].copy_from_slice(&e.value.to_ne_bytes());
        }
        self.file.write_all(&data)
    }
    /// Diagnostic devices must belong to a different seat before any emission.
    pub fn verify_isolated(&self) -> Result<(), Box<dyn std::error::Error>> {
        let path = format!("/sys/devices/virtual/input/{}", self.sysname()?);
        if !std::process::Command::new("udevadm")
            .args(["settle", "--timeout=5"])
            .status()?
            .success()
        {
            return Err("udev did not settle".into());
        }
        let output = std::process::Command::new("udevadm")
            .args(["info", "-q", "property", "-p", &path])
            .output()?;
        if !output.status.success()
            || !String::from_utf8(output.stdout)?
                .lines()
                .any(|line| line == "ID_SEAT=seat-duo2-check")
        {
            return Err("Diagnostic seat isolation missing; refusing to emit".into());
        }
        Ok(())
    }
}
impl Drop for Device {
    fn drop(&mut self) {
        if self.created {
            let _ = bit(&self.file, 0x5502, 0);
        }
    }
}

/// D6 touch mode sequence used by the existing iptsd workers. The caller has
/// validated the device identity/descriptor before granting write access.
pub fn touch_arm_delay(value: Option<&str>) -> io::Result<std::time::Duration> {
    let millis = match value {
        None => 2000,
        Some(value) => value
            .parse::<u64>()
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "Invalid D6 arm delay"))?,
    };
    if !(500..=2000).contains(&millis) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Experimental D6 arm delay must be 500..2000 ms",
        ));
    }
    Ok(std::time::Duration::from_millis(millis))
}

pub fn enable_touch(file: &File, delay: std::time::Duration) -> io::Result<()> {
    for id in [0x41, 0x05] {
        let mut arm = [id, 2];
        buffer(file, 0xc0024806, &mut arm)?;
    }
    std::thread::sleep(delay);
    for id in [0x41, 0x05] {
        let mut active = [0; 186];
        active[0] = id;
        active[1] = 1;
        buffer(file, 0xc0ba4806, &mut active)?;
    }
    Ok(())
}

#[cfg(test)]
mod timing_tests {
    use super::touch_arm_delay;

    #[test]
    fn conservative_default_and_bounded_experiment() {
        assert_eq!(touch_arm_delay(None).unwrap().as_millis(), 2000);
        for ms in ["500", "1000", "2000"] {
            assert_eq!(
                touch_arm_delay(Some(ms)).unwrap().as_millis(),
                ms.parse::<u128>().unwrap()
            );
        }
        for value in [
            "",
            "-1",
            "0",
            "499",
            "2001",
            "1.5",
            "invalid",
            "18446744073709551616",
        ] {
            assert!(touch_arm_delay(Some(value)).is_err());
        }
    }
}
