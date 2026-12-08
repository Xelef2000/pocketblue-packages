//! Linux 64-bit uinput transport. Unsafe code is confined to ioctl calls.
use duo2_pen_core::linux_events::Events;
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
                "invalid pen device metadata",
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
        for value in [330, 320, 321, 331] {
            bit(&device.file, 0x40045565, value)?;
        }
        for value in [0, 1] {
            bit(&device.file, 0x4004556e, value)?;
        }
        let mut setup = [0_u8; 92];
        for (i, v) in [3, vendor, product, 0].iter().enumerate() {
            setup[i * 2..i * 2 + 2].copy_from_slice(&v.to_ne_bytes());
        }
        setup[8..8 + name.len()].copy_from_slice(name.as_bytes());
        buffer(&device.file, 0x405c5503, &mut setup)?;
        for (axis, min, max, res) in [
            (0, 0, 9600, resolution[0]),
            (1, 0, 7200, resolution[1]),
            (24, 0, 4096, 0),
            (26, -9000, 9000, 5730),
            (27, -9000, 9000, 5730),
            (40, 0, 65535, 0),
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
    pub fn emit(&mut self, events: &Events) -> io::Result<()> {
        let mut data = [0_u8; 17 * 24];
        for (i, e) in events.as_slice().iter().enumerate() {
            let o = i * 24;
            data[o + 16..o + 18].copy_from_slice(&e.kind.to_ne_bytes());
            data[o + 18..o + 20].copy_from_slice(&e.code.to_ne_bytes());
            data[o + 20..o + 24].copy_from_slice(&e.value.to_ne_bytes());
        }
        self.file.write_all(&data[..events.len * 24])
    }
}
impl Drop for Device {
    fn drop(&mut self) {
        if self.created {
            let _ = bit(&self.file, 0x5502, 0);
        }
    }
}
